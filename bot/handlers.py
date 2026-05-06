"""
TeleSSHBot — Handlers dos Comandos

Define todos os handlers de comandos e mensagens do bot Telegram.
"""

import logging
from collections.abc import Callable
from functools import wraps

from telegram import Update
from telegram.ext import ContextTypes

from bot.security import is_authorized, is_command_blocked
from bot.ssh_client import SSHManager
from bot.utils import (
    format_error,
    format_output,
    get_ip_command,
    get_sysinfo_command,
    truncate_command_display,
)

logger = logging.getLogger(__name__)


def authorized_only(func: Callable) -> Callable:
    """
    Decorator que restringe o handler apenas a usuários autorizados.
    Verifica o user_id contra a whitelist antes de executar o handler.
    """

    @wraps(func)
    async def wrapper(
        update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        user = update.effective_user
        if not user:
            return

        authorized_users = context.bot_data.get("authorized_users", [])

        if not is_authorized(user.id, authorized_users):
            await update.message.reply_text(
                "🚫 *Acesso negado.*\n"
                f"Seu ID (`{user.id}`) não está autorizado.",
                parse_mode="Markdown",
            )
            return

        await func(update, context)

    return wrapper


def get_ssh(context: ContextTypes.DEFAULT_TYPE) -> SSHManager:
    """Obtém a instância do SSHManager a partir do contexto do bot."""
    return context.bot_data["ssh_manager"]


# ============================================================
# Handlers de Comandos
# ============================================================


async def start_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler para /start — Mensagem de boas-vindas."""
    user = update.effective_user
    await update.message.reply_text(
        f"👋 Olá, *{user.first_name}*\\!\n\n"
        "Eu sou o *TeleSSHBot* 🤖🔒\n\n"
        "Posso executar comandos no seu computador via SSH, "
        "diretamente pelo Telegram\\.\n\n"
        "📋 *Comandos disponíveis:*\n"
        "`/help` — Lista de comandos\n"
        "`/status` — Status da conexão SSH\n"
        "`/exec <cmd>` — Executar comando\n"
        "`/upload <caminho>` — Baixar arquivo\n"
        "`/sysinfo` — Info do sistema\n"
        "`/ip` — Endereço IP\n\n"
        "💡 Ou simplesmente envie um texto e ele será "
        "executado como comando shell\\.",
        parse_mode="MarkdownV2",
    )


@authorized_only
async def help_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler para /help — Lista todos os comandos."""
    await update.message.reply_text(
        "📋 *Comandos disponíveis:*\n\n"
        "🟢 `/start` — Mensagem de boas-vindas\n"
        "❓ `/help` — Esta mensagem\n"
        "📡 `/status` — Verifica conexão SSH\n"
        "⚡ `/exec <comando>` — Executa um comando shell\n"
        "📁 `/upload <caminho>` — Envia arquivo do servidor\n"
        "🖥️ `/sysinfo` — CPU, RAM, disco, uptime\n"
        "🌐 `/ip` — IP público e local\n\n"
        "💡 *Dica:* Envie qualquer texto sem `/` e ele será "
        "executado como comando shell.",
        parse_mode="Markdown",
    )


@authorized_only
async def status_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler para /status — Verifica a conexão SSH."""
    ssh = get_ssh(context)

    if ssh.is_connected():
        await update.message.reply_text(
            f"✅ *Conectado* via SSH\n\n"
            f"🖥️ Host: `{ssh.host}`\n"
            f"🔌 Porta: `{ssh.port}`\n"
            f"👤 Usuário: `{ssh.username}`",
            parse_mode="Markdown",
        )
    else:
        # Tentar reconectar
        msg = await update.message.reply_text("🔄 Reconectando...")
        if ssh.connect():
            await msg.edit_text(
                f"✅ *Reconectado* com sucesso\\!\n\n"
                f"🖥️ Host: `{ssh.host}`\n"
                f"🔌 Porta: `{ssh.port}`\n"
                f"👤 Usuário: `{ssh.username}`",
                parse_mode="MarkdownV2",
            )
        else:
            await msg.edit_text(
                "❌ *Não foi possível conectar.*\n\n"
                "Verifique as configurações SSH no `.env`.",
                parse_mode="Markdown",
            )


@authorized_only
async def exec_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler para /exec <comando> — Executa um comando shell."""
    if not context.args:
        await update.message.reply_text(
            "⚠️ Use: `/exec <comando>`\n\n"
            "Exemplo: `/exec ls -la`",
            parse_mode="Markdown",
        )
        return

    command = " ".join(context.args)
    await _execute_and_reply(update, context, command)


@authorized_only
async def upload_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler para /upload <caminho> — Envia arquivo do servidor."""
    if not context.args:
        await update.message.reply_text(
            "⚠️ Use: `/upload <caminho_do_arquivo>`\n\n"
            "Exemplo: `/upload /home/user/documento.txt`",
            parse_mode="Markdown",
        )
        return

    remote_path = " ".join(context.args)
    ssh = get_ssh(context)

    msg = await update.message.reply_text(f"📥 Baixando `{remote_path}`...")

    buffer, result = ssh.download_file(remote_path)

    if buffer is None:
        await msg.edit_text(result, parse_mode="Markdown")
    else:
        await msg.delete()
        await update.message.reply_document(
            document=buffer,
            filename=result,
            caption=f"📁 `{remote_path}`",
            parse_mode="Markdown",
        )


@authorized_only
async def sysinfo_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler para /sysinfo — Mostra informações do sistema."""
    ssh = get_ssh(context)
    msg = await update.message.reply_text("🔍 Coletando informações...")

    command = get_sysinfo_command()
    stdout, stderr, exit_code = ssh.execute(command)

    response = format_output(stdout)
    if stderr:
        response += "\n" + format_error(stderr)

    await msg.edit_text(response, parse_mode="Markdown")


@authorized_only
async def ip_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler para /ip — Mostra IP público e local."""
    ssh = get_ssh(context)
    msg = await update.message.reply_text("🔍 Obtendo IP...")

    command = get_ip_command()
    stdout, stderr, exit_code = ssh.execute(command)

    response = format_output(stdout)
    await msg.edit_text(response, parse_mode="Markdown")


@authorized_only
async def text_message_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """
    Handler para mensagens de texto — Trata como comando shell.
    Qualquer texto enviado (sem /) é executado como comando.
    """
    command = update.message.text.strip()

    if not command:
        return

    await _execute_and_reply(update, context, command)


# ============================================================
# Helpers
# ============================================================


async def _execute_and_reply(
    update: Update, context: ContextTypes.DEFAULT_TYPE, command: str
) -> None:
    """
    Verifica, executa um comando via SSH e envia a resposta.

    Args:
        update: Update do Telegram.
        context: Contexto do bot.
        command: Comando shell a ser executado.
    """
    # Verificar se o comando é bloqueado
    if is_command_blocked(command):
        await update.message.reply_text(
            "⛔ *Comando bloqueado por segurança.*\n\n"
            f"O comando `{truncate_command_display(command)}` "
            "foi identificado como potencialmente perigoso.",
            parse_mode="Markdown",
        )
        return

    ssh = get_ssh(context)

    display_cmd = truncate_command_display(command)
    msg = await update.message.reply_text(f"⚡ Executando: `{display_cmd}`...")

    stdout, stderr, exit_code = ssh.execute(command)

    # Montar resposta
    parts = []

    if exit_code == 0:
        parts.append(f"✅ *Exit code:* `{exit_code}`")
    else:
        parts.append(f"❌ *Exit code:* `{exit_code}`")

    if stdout:
        parts.append(format_output(stdout))

    if stderr:
        parts.append(format_error(stderr))

    if not stdout and not stderr:
        parts.append("_Comando executado sem output._")

    response = "\n\n".join(parts)

    # Telegram tem limite de 4096 caracteres
    if len(response) > 4096:
        response = response[:4090] + "\n..."

    try:
        await msg.edit_text(response, parse_mode="Markdown")
    except Exception:
        # Se falhar com Markdown, tenta sem formatação
        await msg.edit_text(response)
