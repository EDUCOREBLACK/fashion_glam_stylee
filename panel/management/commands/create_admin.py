"""Crea (o actualiza) la cuenta que gestiona el panel de mantenimiento.

Uso:
    python manage.py create_admin

Las credenciales se leen de variables de entorno para no dejar contraseñas
ni en el código ni en el historial del shell:

    PANEL_ADMIN_USERNAME   usuario de acceso al panel
    PANEL_ADMIN_PASSWORD   contraseña
    PANEL_ADMIN_EMAIL      email (opcional)

En los contenedores esta tarea la ejecuta el entrypoint de forma automática.
"""

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = (
        "Crea o actualiza el usuario staff que gestiona el panel de mantenimiento "
        "(/panel/). Si el usuario ya existe, solo se actualizan contraseña, email "
        "y permisos."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--username",
            default=os.environ.get("PANEL_ADMIN_USERNAME"),
            help="Usuario de acceso al panel (o PANEL_ADMIN_USERNAME).",
        )
        parser.add_argument(
            "--password",
            default=os.environ.get("PANEL_ADMIN_PASSWORD"),
            help="Contraseña del usuario (o PANEL_ADMIN_PASSWORD).",
        )
        parser.add_argument(
            "--email",
            default=os.environ.get("PANEL_ADMIN_EMAIL", ""),
            help="Email del usuario (o PANEL_ADMIN_EMAIL).",
        )
        parser.add_argument(
            "--staff-only",
            action="store_true",
            help=(
                "Crea un usuario con is_staff pero sin permisos de superusuario. "
                "Por defecto se crea superusuario."
            ),
        )

    def handle(self, *args, **options):
        username = (options["username"] or "").strip()
        password = options["password"] or ""

        if not username:
            raise CommandError(
                "Falta el usuario. Usa --username o define PANEL_ADMIN_USERNAME."
            )
        if not password:
            raise CommandError(
                "Falta la contraseña. Usa --password o define PANEL_ADMIN_PASSWORD."
            )
        if len(password) < 8:
            raise CommandError(
                "La contraseña debe tener al menos 8 caracteres. "
                "Es una cuenta con acceso a los pedidos de clientes."
            )

        is_superuser = not options["staff_only"]
        user_model = get_user_model()

        user, created = user_model.objects.get_or_create(
            username=username,
            defaults={
                "email": options["email"],
                "is_staff": True,
                "is_superuser": is_superuser,
                "is_active": True,
            },
        )

        if not created:
            # Solo se actualiza lo necesario; no se toca el estado de activo.
            changed = []
            if user.email != options["email"]:
                user.email = options["email"]
                changed.append("email")
            if not user.is_staff:
                user.is_staff = True
                changed.append("is_staff")
            if user.is_superuser != is_superuser:
                user.is_superuser = is_superuser
                changed.append("is_superuser")
            user.set_password(password)
            user.save()
            if changed:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Usuario «{username}» actualizado ({', '.join(changed)})."
                    )
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS(f"Usuario «{username}» actualizado.")
                )
            self.stdout.write("Contraseña restablecida.")
            return

        user.set_password(password)
        user.save()
        self.stdout.write(
            self.style.SUCCESS(
                f"Usuario «{username}» creado"
                f"{' (superusuario)' if is_superuser else ' (staff)'}."
            )
        )
