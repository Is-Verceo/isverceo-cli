import click
from auth import verify_and_set_token
from projects import list_my_projects, get_project_status
from deploy import execute_cli_deployment

@click.group()
def cli():
    """IsVerceo CLI — Despliega e inspecciona tus microservicios directo desde tu terminal."""
    pass

@cli.command()
@click.option('--set', 'token', help='Asigna la API Key criptográfica generada en el Front.')
@click.option('--gateway', 'gateway_url', help='Opcional: Redirige las llamadas a una IP o dominio Traefik específico.')
def auth(token, gateway_url):
    """Autentica y vincula la CLI con tu clúster PaaS."""
    if token:
        verify_and_set_token(token, gateway_url)
    else:
        click.print_help()

@cli.command(name="list")
def list_projects():
    """Lista las aplicaciones registradas en tu Tenant activo."""
    list_my_projects()

@cli.command()
@click.argument('project_id')
def status(project_id):
    """Muestra la salud e inspección de réplicas en Docker Swarm."""
    get_project_status(project_id)

@cli.command()
@click.argument('path', type=click.Path(exists=True), default=".")
@click.option('--name', '-n', help="Nombre del proyecto para la creación express sin prompts.")
def deploy(path, name):
    """Empaqueta, vincula y despliega el código del directorio indicado en un solo paso."""
    from config import load_config
    from deploy import execute_cli_deployment
    config = load_config()
    
    if not config.get("api_key"):
        click.print("[bold red]Error:[/bold red] No estás autenticado. Ejecuta primero: isverceo auth --set <token>")
        return
        
    execute_cli_deployment(config, path, name)

if __name__ == '__main__':
    cli()