"""
TeleSSHBot — Cliente SSH

Wrapper do Paramiko para gerenciar conexões SSH e execução de comandos.
"""

import io
import logging
import os
from pathlib import Path

import paramiko

logger = logging.getLogger(__name__)


class SSHManager:
    """Gerencia uma conexão SSH usando Paramiko."""

    def __init__(
        self,
        host: str,
        port: int = 22,
        username: str = "",
        password: str | None = None,
        key_path: str | None = None,
        timeout: int = 30,
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.key_path = key_path
        self.timeout = timeout
        self._client: paramiko.SSHClient | None = None

    def connect(self) -> bool:
        """
        Estabelece conexão SSH.

        Returns:
            True se conectou com sucesso, False caso contrário.
        """
        try:
            self._client = paramiko.SSHClient()
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            connect_kwargs = {
                "hostname": self.host,
                "port": self.port,
                "username": self.username,
                "timeout": self.timeout,
            }

            # Autenticação por chave privada (preferido)
            if self.key_path:
                expanded_path = os.path.expanduser(self.key_path)
                if os.path.exists(expanded_path):
                    connect_kwargs["key_filename"] = expanded_path
                    logger.info(
                        "🔑 Usando chave privada: %s", expanded_path
                    )
                else:
                    logger.warning(
                        "⚠️ Chave privada não encontrada: %s", expanded_path
                    )
                    if self.password:
                        connect_kwargs["password"] = self.password
            elif self.password:
                connect_kwargs["password"] = self.password

            self._client.connect(**connect_kwargs)
            logger.info("✅ Conectado via SSH a %s:%s", self.host, self.port)
            return True

        except paramiko.AuthenticationException:
            logger.error("❌ Falha na autenticação SSH para %s", self.host)
            self._client = None
            return False
        except paramiko.SSHException as e:
            logger.error("❌ Erro SSH: %s", e)
            self._client = None
            return False
        except Exception as e:
            logger.error("❌ Erro ao conectar: %s", e)
            self._client = None
            return False

    def disconnect(self) -> None:
        """Fecha a conexão SSH."""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("🔌 Conexão SSH encerrada")

    def is_connected(self) -> bool:
        """
        Verifica se a conexão SSH está ativa.

        Returns:
            True se conectado e a conexão está funcional.
        """
        if self._client is None:
            return False

        transport = self._client.get_transport()
        if transport is None or not transport.is_active():
            return False

        # Testa a conexão enviando um pacote keepalive
        try:
            transport.send_ignore()
            return True
        except Exception:
            return False

    def _ensure_connected(self) -> bool:
        """Garante que a conexão está ativa, reconectando se necessário."""
        if not self.is_connected():
            logger.info("🔄 Reconectando SSH...")
            return self.connect()
        return True

    def execute(self, command: str) -> tuple[str, str, int]:
        """
        Executa um comando via SSH.

        Args:
            command: Comando shell a ser executado.

        Returns:
            Tupla (stdout, stderr, exit_code)
        """
        if not self._ensure_connected():
            return "", "❌ Não foi possível conectar via SSH.", -1

        try:
            stdin, stdout, stderr = self._client.exec_command(
                command, timeout=self.timeout
            )

            exit_code = stdout.channel.recv_exit_status()
            out = stdout.read().decode("utf-8", errors="replace")
            err = stderr.read().decode("utf-8", errors="replace")

            logger.info(
                "🖥️ Comando: %s | Exit: %d | Output: %d chars",
                command[:80],
                exit_code,
                len(out),
            )

            return out, err, exit_code

        except Exception as e:
            logger.error("❌ Erro ao executar comando: %s", e)
            return "", f"❌ Erro ao executar: {e}", -1

    def download_file(self, remote_path: str) -> tuple[io.BytesIO | None, str]:
        """
        Faz download de um arquivo do servidor remoto.

        Args:
            remote_path: Caminho do arquivo no servidor.

        Returns:
            Tupla (bytes_buffer, filename) ou (None, error_message)
        """
        if not self._ensure_connected():
            return None, "❌ Não foi possível conectar via SSH."

        try:
            sftp = self._client.open_sftp()

            # Verificar se o arquivo existe
            try:
                file_stat = sftp.stat(remote_path)
            except FileNotFoundError:
                sftp.close()
                return None, f"❌ Arquivo não encontrado: {remote_path}"

            # Limitar tamanho (50MB)
            max_size = 50 * 1024 * 1024
            if file_stat.st_size and file_stat.st_size > max_size:
                sftp.close()
                size_mb = file_stat.st_size / (1024 * 1024)
                return None, f"❌ Arquivo muito grande: {size_mb:.1f}MB (máx: 50MB)"

            # Download para buffer em memória
            buffer = io.BytesIO()
            sftp.getfo(remote_path, buffer)
            buffer.seek(0)
            sftp.close()

            filename = Path(remote_path).name
            logger.info(
                "📥 Arquivo baixado: %s (%d bytes)",
                remote_path,
                buffer.getbuffer().nbytes,
            )
            return buffer, filename

        except Exception as e:
            logger.error("❌ Erro ao baixar arquivo: %s", e)
            return None, f"❌ Erro ao baixar: {e}"
