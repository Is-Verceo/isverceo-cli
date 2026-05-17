import requests
from rich.console import Console
from rich.table import Table
from config import load_config

console = Console()

def get_headers_or_exit(config):
    if not config["api_key"]:
      console.print("[bold red]✕ Error:[/bold red] No estás autenticado. Ejecuta: [bold]isverceo auth --set <token>[/bold]")
      exit(1)
    return {"x-api-key": config["api_key"]}

def list_my_projects():
    """Muestra una tabla con los proyectos del Tenant."""
    config = load_config()
    headers = get_headers_or_exit(config)
    endpoint = f"{config['gateway_url'].rstrip('/')}/api/cli/projects"

    with console.status("[bold dim]Consultando clúster...", spinner="dots"):
        try:
            response = requests.get(endpoint, headers=headers, timeout=15)
            if response.status_code != 200:
                console.print(f"[bold red]✕ Error ({response.status_code}):[/bold red] No se pudo leer la lista.")
                return

            projects = response.json().get("data", [])
            if not projects:
                console.print("[dim]No tienes proyectos creados en este Tenant.[/dim]")
                return

            table = Table(title="Tus Aplicaciones en IsVerceo", title_style="bold uppercase text-xs")
            
            table.add_column("Project ID", style="dim", no_wrap=True)
            table.add_column("Nombre", style="bold")
            table.add_column("Subdominio", style="cyan")
            table.add_column("Framework", style="magenta")

            for p in projects:
                table.add_row(p.get("id"), p.get("name"), p.get("subdomain", "N/A"), p.get("framework", "detecting"))
            
            console.print("\n", table, "\n")
        except Exception as e:
            console.print(f"[bold red]✕ Error de conexión:[/bold red] {str(e)}")

def get_project_status(project_id):
    """Muestra el estado de salud y réplicas de Docker Swarm."""
    config = load_config()
    headers = get_headers_or_exit(config)
    endpoint = f"{config['gateway_url'].rstrip('/')}/api/cli/projects/{project_id}/status"

    with console.status("[bold dim]Inspeccionando contenedores...", spinner="dots"):
        try:
            response = requests.get(endpoint, headers=headers, timeout=15)
            if response.status_code != 200:
                console.print(f"[bold red]✕ Error ({response.status_code}):[/bold red] Proyecto no encontrado.")
                return

            status_data = response.json().get("data", {})
            container = status_data.get("container") or {}

            console.print(f"\n[bold]ESTADO DEL PROYECTO: {project_id}[/bold]")
            console.print(f"[dim]Estado Interno PaaS:[/dim] {status_data.get('internalStatus')}")
            
            replicas = container.get("replicas", "0/0")
            is_running = container.get("isRunning", False)
            color = "emerald" if is_running else "red"
            
            console.print(f"[dim]Réplicas Swarm   :[/dim] [bold {color}]{replicas}[/bold {color}]")
            console.print(f"[dim]Mensaje Clúster   :[/dim] {container.get('message', 'Offline')}\n")
        except Exception as e:
            console.print(f"[bold red]✕ Error de conexión:[/bold red] {str(e)}")