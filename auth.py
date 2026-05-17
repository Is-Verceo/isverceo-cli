import click
import requests
from rich.console import Console
from config import save_config, load_config

console = Console()

def verify_and_set_token(token, gateway_url=None):
    """Valida el token contra el API Gateway y lo persiste localmente."""
    config = load_config()
    url = gateway_url if gateway_url else config["gateway_url"]
    
    endpoint = f"{url.rstrip('/')}/api/cli/auth/verify"
    headers = {"x-api-key": token}

    with console.status("[bold dim]Verificando credenciales con el clúster IsVerceo...", spinner="dots"):
        try:
            response = requests.post(endpoint, headers=headers, timeout=15)
            
            if response.status_code == 200:
                res_data = response.json()
                user_email = res_data["data"]["email"]
                tenant_id = res_data["data"]["tenantId"]
                plan = res_data["data"]["plan"]

                # Si el Gateway da el OK, guardamos la configuración local
                save_config(api_key=token, gateway_url=url)
                
                console.print(f"\n[bold emerald]✔ Autenticación exitosa![/bold emerald]")
                console.print(f"[dim]Usuario:[/dim] [bold]{user_email}[/bold]")
                console.print(f"[dim]Tenant :[/dim] {tenant_id}")
                console.print(f"[dim]Plan   :[/dim] [bold cyan]{plan}[/bold cyan]\n")
            elif response.status_code == 401:
                console.print("\n[bold red]✕ Error:[/bold red] El token proporcionado es inválido o ya fue revocado.\n")
            else:
                console.print(f"\n[bold red]✕ Error ({response.status_code}):[/bold red] No se pudo validar en el servidor.\n")
        except requests.exceptions.RequestException as e:
            console.print(f"\n[bold red]✕ Error de conexión:[/bold red] No se pudo contactar al API Gateway en {url}.\n")