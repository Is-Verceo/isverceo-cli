import os
import json
import io
import tarfile
import click
import requests
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, DownloadColumn

console = Console()

LOCAL_LINK_FILE = os.path.join(".isverceo", "project.json")

def load_local_link(target_dir):
    """Busca si el directorio ya cuenta con una vinculación activa."""
    link_path = os.path.join(target_dir, LOCAL_LINK_FILE)
    if os.path.exists(link_path):
        try:
            with open(link_path, "r") as f:
                data = json.load(f)
                # Validar que no traiga un ID nulo o corrupto de vueltas pasadas
                if data.get("project_id") and data.get("project_id") != "None":
                    return data
        except Exception:
            return None
    return None

def save_local_link(target_dir, project_id, name):
    """Guarda la metadata del proyecto en la carpeta correspondiente."""
    dot_folder = os.path.join(target_dir, ".isverceo")
    os.makedirs(dot_folder, exist_ok=True)
    link_path = os.path.join(dot_folder, "project.json")
    with open(link_path, "w") as f:
        json.dump({"project_id": project_id, "name": name}, f, indent=2)

def read_gitignore(target_dir):
    """Filtra la basura de node_modules usando el .gitignore de la ruta objetivo."""
    ignored = {".git", ".isverceorc", ".isverceo", "__pycache__", "node_modules"}
    gitignore_path = os.path.join(target_dir, ".gitignore")
    if os.path.exists(gitignore_path):
        with open(gitignore_path, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    ignored.add(line.rstrip("/"))
    return ignored

def make_tarfile_in_memory(target_dir):
    """Comprime la ruta confirmada aplicando las exclusiones dinámicas."""
    ignored_patterns = read_gitignore(target_dir)
    tar_buffer = io.BytesIO()

    def filter_ignored(tarinfo):
        name = os.path.basename(tarinfo.name)
        if name in ignored_patterns:
            return None
        return tarinfo

    with tarfile.open(fileobj=tar_buffer, mode="w:gz") as tar:
        tar.add(target_dir, arcname=".", filter=filter_ignored)
    
    tar_buffer.seek(0)
    return tar_buffer

class ProgressReadStream(object):
    def __init__(self, buffer, progress_callback):
        self.buffer = buffer
        self.progress_callback = progress_callback

    def read(self, n=-1):
        chunk = self.buffer.read(n)
        if chunk:
            self.progress_callback(len(chunk))
        return chunk

def execute_cli_deployment(config, path_arg, name_arg=None):
    """Flujo premium: Acepta argumentos directos por consola o interactivos."""
    from projects import get_headers_or_exit
    headers = get_headers_or_exit(config)
    gateway_url = config['gateway_url'].rstrip('/')

    # Resolver de forma limpia la ruta absoluta del objetivo
    target_dir = os.path.abspath(path_arg)
    
    if not os.path.exists(target_dir) or not os.path.isdir(target_dir):
        console.print(f"[bold red]✕ Error:[/bold red] La ruta '{target_dir}' no es válida.\n")
        return

    # Cambiar el directorio de ejecución de Python a la carpeta del proyecto
    os.chdir(target_dir)

    # 1. INTENTAR LEER VINCULACIÓN EXISTENTE
    local_link = load_local_link(target_dir)
    project_id = None
    project_name = ""

    if local_link:
        project_id = local_link["project_id"]
        project_name = local_link["name"]
        console.print(f"[bold cyan]▲ Desplegando sobre proyecto existente:[/bold cyan] {project_name} [dim]({project_id})[/dim]")
    else:
        console.print("[bold yellow]🚀 No se detectó ninguna vinculación previa en esta ruta.[/bold yellow]")
        
        # ─── LÓGICA INTELIGENTE DE NOMBRE ───
        # Si el usuario pasó el flag '--name', lo usamos directo. Si no, abrimos el prompt interactivo.
        if name_arg:
            project_name = name_arg.lower().replace(" ", "-")
        else:
            default_name = os.path.basename(target_dir).lower().replace(" ", "-")
            project_name = click.prompt("¿Cómo quieres que se llame tu nuevo proyecto en IsVerceo?", default=default_name)
        
        # Registrar la metadata en la base de datos a través de NestJS
        express_endpoint = f"{gateway_url}/api/cli/projects/express"
        
        with console.status(f"[bold dim]Creando ranura express para '{project_name}'...", spinner="dots"):
            try:
                res = requests.post(express_endpoint, json={"name": project_name}, headers=headers, timeout=15)
                if res.status_code != 201:
                    error_msg = res.json().get("message", "Error registrando metadata.")
                    console.print(f"[bold red]✕ Error express ({res.status_code}):[/bold red] {error_msg}\n")
                    return
                
                res_data = res.json().get("data", {})
                project_id = res_data.get("projectId")
                
                if not project_id or project_id == "None":
                    console.print("[bold red]✕ Error:[/bold red] El Gateway retornó una firma de ID inválida.\n")
                    return
                
                # Escribir el archivo .isverceo/project.json de forma local
                save_local_link(target_dir, project_id, project_name)
                console.print(f"[bold emerald]✔ ¡Proyecto '{project_name}' registrado exitosamente![/bold emerald]")
            except Exception as e:
                console.print(f"[bold red]✕ Error de comunicación con el Gateway:[/bold red] {str(e)}\n")
                return

    # 2. PROCESO TOTALMENTE AUTOMÁTICO DE COMPRESIÓN Y SUBIDA
    console.print("[bold dim]📦 Comprimiendo código fuente...")
    tar_buffer = make_tarfile_in_memory(target_dir)
    total_size = len(tar_buffer.getvalue())

    console.print(f"[dim]Peso del paquete de transferencia: { (total_size / 1024 / 1024):.2f } MB[/dim]\n")

    deploy_endpoint = f"{gateway_url}/api/cli/deploy/{project_id}"

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=40, complete_style="green", finished_style="green"),
        DownloadColumn(),
    )

    task_id = progress.add_task(f"[cyan]Subiendo bytes de {project_name} a IsVerceo...", total=total_size)

    def progress_callback(chunk_len):
        progress.update(task_id, advance=chunk_len)

    stream = ProgressReadStream(tar_buffer, progress_callback)
    files = {'file': ('source.tar.gz', stream, 'application/gzip')}

    with progress:
        try:
            response = requests.post(deploy_endpoint, files=files, headers=headers)
            if response.status_code in [200, 201, 202]:
                progress.update(task_id, completed=total_size)
                console.print(f"\n[bold emerald]✔ ¡Despliegue procesado con éxito en IsVerceo PaaS![/bold emerald]\n")
            else:
                error_msg = response.json().get("message", "Exceso de cuotas globales de almacenamiento.")
                console.print(f"\n[bold red]✕ Despliegue denegado ({response.status_code}):[/bold red] {error_msg}\n")
        except Exception as e:
            console.print(f"\n[bold red]✕ Error crítico de transferencia:[/bold red] {str(e)}\n")