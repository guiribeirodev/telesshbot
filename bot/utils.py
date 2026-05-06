"""
TeleSSHBot — Utilitários

Funções auxiliares para formatação e informações do sistema.
"""

# Limite do Telegram para mensagens (4096 caracteres)
TELEGRAM_MAX_LENGTH = 4096

# Margem para formatação (backticks, reticências, etc.)
FORMAT_MARGIN = 20


def format_output(text: str, max_length: int = TELEGRAM_MAX_LENGTH) -> str:
    """
    Formata o output de um comando para enviar no Telegram.

    - Envolve em bloco de código (monospace)
    - Trunca se exceder o limite do Telegram
    - Trata texto vazio

    Args:
        text: Texto do output do comando.
        max_length: Tamanho máximo da mensagem.

    Returns:
        Texto formatado para o Telegram.
    """
    if not text or not text.strip():
        return "_Sem output_"

    text = text.strip()

    # Reservar espaço para ``` de abertura e fechamento + margem
    usable_length = max_length - FORMAT_MARGIN

    if len(text) > usable_length:
        text = text[:usable_length] + "\n... (truncado)"

    # Escapar backticks dentro do texto para não quebrar a formatação
    text = text.replace("```", "` ` `")

    return f"```\n{text}\n```"


def format_error(error: str) -> str:
    """
    Formata uma mensagem de erro.

    Args:
        error: Texto do erro.

    Returns:
        Texto formatado com emoji de erro.
    """
    if not error or not error.strip():
        return ""
    return f"⚠️ *Erro:*\n```\n{error.strip()}\n```"


def get_sysinfo_command() -> str:
    """
    Retorna o comando shell para obter informações do sistema.

    Returns:
        Comando shell que coleta CPU, memória, disco e uptime.
    """
    return (
        'echo "🖥️ SISTEMA"; '
        "uname -snrmo; "
        'echo ""; '
        'echo "⏱️ UPTIME"; '
        "uptime; "
        'echo ""; '
        'echo "🧠 MEMÓRIA"; '
        "free -h; "
        'echo ""; '
        'echo "💾 DISCO"; '
        "df -h / --output=size,used,avail,pcent; "
        'echo ""; '
        'echo "🔥 CPU"; '
        "top -bn1 | head -5; "
        'echo ""; '
        'echo "🌡️ CARGA"; '
        "cat /proc/loadavg"
    )


def get_ip_command() -> str:
    """
    Retorna o comando shell para obter informações de IP.

    Returns:
        Comando shell que coleta IP local e público.
    """
    return (
        'echo "🏠 IP Local:"; '
        "hostname -I; "
        'echo ""; '
        'echo "🌐 IP Público:"; '
        "curl -s ifconfig.me 2>/dev/null "
        "|| curl -s icanhazip.com 2>/dev/null "
        "|| echo 'Não foi possível obter IP público'"
    )


def truncate_command_display(command: str, max_length: int = 60) -> str:
    """
    Trunca um comando para exibição nos logs/mensagens.

    Args:
        command: Comando original.
        max_length: Tamanho máximo.

    Returns:
        Comando truncado se necessário.
    """
    if len(command) <= max_length:
        return command
    return command[:max_length] + "..."
