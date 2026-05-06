"""
TeleSSHBot — Módulo de Segurança

Gerencia autorização de usuários e bloqueio de comandos perigosos.
"""

import logging
import re

logger = logging.getLogger(__name__)

# Padrões de comandos perigosos que serão bloqueados
BLOCKED_PATTERNS = [
    r"rm\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*r[a-zA-Z]*\s+/\s*$",  # rm -rf /
    r"rm\s+(-[a-zA-Z]*\s+)*-[a-zA-Z]*r[a-zA-Z]*\s+/\*",     # rm -rf /*
    r"mkfs\.",                                                  # mkfs.ext4, etc.
    r"dd\s+.*of=/dev/[sh]d",                                   # dd sobre discos
    r":\(\)\{\s*:\|:\s*&\s*\};:",                              # fork bomb
    r">\s*/dev/[sh]d",                                          # sobrescrever disco
    r"chmod\s+(-[a-zA-Z]*\s+)*777\s+/\s*$",                   # chmod 777 /
    r"chown\s+.*\s+/\s*$",                                     # chown na raiz
    r"wget\s+.*\|\s*sh",                                       # download & execute
    r"curl\s+.*\|\s*sh",                                       # download & execute
    r"curl\s+.*\|\s*bash",                                     # download & execute
    r"shutdown",                                                # desligar
    r"reboot",                                                  # reiniciar
    r"init\s+[06]",                                             # desligar/reiniciar
    r"systemctl\s+(halt|poweroff|reboot)",                      # desligar/reiniciar
]

# Compilar os padrões uma vez
_compiled_patterns = [re.compile(p, re.IGNORECASE) for p in BLOCKED_PATTERNS]


def is_authorized(user_id: int, authorized_users: list[int]) -> bool:
    """
    Verifica se o user_id está na lista de usuários autorizados.

    Args:
        user_id: ID do Telegram do usuário.
        authorized_users: Lista de IDs autorizados.

    Returns:
        True se autorizado, False caso contrário.
    """
    authorized = user_id in authorized_users
    if not authorized:
        logger.warning(
            "🚫 Tentativa de acesso não autorizado pelo user_id: %s", user_id
        )
    return authorized


def is_command_blocked(command: str) -> bool:
    """
    Verifica se um comando corresponde a algum padrão perigoso bloqueado.

    Args:
        command: Comando shell a ser verificado.

    Returns:
        True se o comando deve ser bloqueado, False caso contrário.
    """
    cmd_stripped = command.strip()

    for pattern in _compiled_patterns:
        if pattern.search(cmd_stripped):
            logger.warning("⛔ Comando bloqueado: %s", cmd_stripped)
            return True

    return False


def parse_authorized_users(users_str: str) -> list[int]:
    """
    Faz parse da string de usuários autorizados (separados por vírgula)
    para uma lista de inteiros.

    Args:
        users_str: String como "123456,789012"

    Returns:
        Lista de user IDs como inteiros.
    """
    if not users_str:
        return []

    user_ids = []
    for uid in users_str.split(","):
        uid = uid.strip()
        if uid.isdigit():
            user_ids.append(int(uid))
        else:
            logger.warning("User ID inválido ignorado: %s", uid)

    return user_ids
