"""
TeleSSHBot — Entry Point

Inicializa o bot de Telegram com acesso SSH.

Uso:
    python -m bot.main
    ou
    python bot/main.py
"""

import logging
import os
import sys

from dotenv import load_dotenv
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
)

from bot.handlers import (
    exec_command,
    help_command,
    ip_command,
    start_command,
    status_command,
    sysinfo_command,
    text_message_handler,
    upload_command,
)
from bot.security import parse_authorized_users
from bot.ssh_client import SSHManager

# Configurar logging
logging.basicConfig(
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("telesshbot.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("TeleSSHBot")


def main() -> None:
    """Inicializa e roda o bot."""

    # Carregar variáveis de ambiente
    load_dotenv()

    # ---- Validar configurações ----
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token or token == "seu_token_aqui":
        logger.error("❌ TELEGRAM_BOT_TOKEN não configurado no .env")
        sys.exit(1)

    users_str = os.getenv("AUTHORIZED_USERS", "")
    authorized_users = parse_authorized_users(users_str)
    if not authorized_users:
        logger.error("❌ AUTHORIZED_USERS não configurado no .env")
        sys.exit(1)

    ssh_host = os.getenv("SSH_HOST", "localhost")
    ssh_port = int(os.getenv("SSH_PORT", "22"))
    ssh_username = os.getenv("SSH_USERNAME", "")
    ssh_password = os.getenv("SSH_PASSWORD", "") or None
    ssh_key_path = os.getenv("SSH_KEY_PATH", "") or None
    ssh_timeout = int(os.getenv("SSH_COMMAND_TIMEOUT", "30"))

    if not ssh_username:
        logger.error("❌ SSH_USERNAME não configurado no .env")
        sys.exit(1)

    # ---- Inicializar SSH ----
    ssh_manager = SSHManager(
        host=ssh_host,
        port=ssh_port,
        username=ssh_username,
        password=ssh_password,
        key_path=ssh_key_path,
        timeout=ssh_timeout,
    )

    logger.info("🔌 Conectando SSH a %s:%s...", ssh_host, ssh_port)
    if not ssh_manager.connect():
        logger.warning(
            "⚠️ Não foi possível conectar via SSH na inicialização. "
            "O bot tentará reconectar automaticamente."
        )

    # ---- Inicializar Bot ----
    logger.info("🤖 Iniciando TeleSSHBot...")
    logger.info("👥 Usuários autorizados: %s", authorized_users)

    app = ApplicationBuilder().token(token).build()

    # Armazenar dados compartilhados no contexto
    app.bot_data["ssh_manager"] = ssh_manager
    app.bot_data["authorized_users"] = authorized_users

    # ---- Registrar Handlers ----
    # Comandos
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("exec", exec_command))
    app.add_handler(CommandHandler("upload", upload_command))
    app.add_handler(CommandHandler("sysinfo", sysinfo_command))
    app.add_handler(CommandHandler("ip", ip_command))

    # Mensagens de texto (trata como comando shell)
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND, text_message_handler
        )
    )

    # ---- Rodar ----
    logger.info("✅ Bot pronto! Aguardando mensagens...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
