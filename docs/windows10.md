# Guia Windows 10 Para SCSP

## Requisitos

- Windows 10 22H2 de 64 bits.
- Virtualizacion activa en BIOS/UEFI.
- WSL2 y Docker Desktop funcionando.
- La red debe estar marcada como privada.

## Primer arranque

1. Instala Docker Desktop y habilita el motor WSL2.
2. Copia la carpeta del proyecto a una ruta estable, por ejemplo `C:\SCSP`.
3. Edita `.env` y cambia `DJANGO_SUPERUSER_PASSWORD`.
4. Abre PowerShell en la carpeta del proyecto.
5. Ejecuta:

```powershell
docker compose up -d --build
```

6. En la PC principal entra a `http://localhost:8000`.
7. En otra PC de la misma red entra a `http://IP-DE-LA-PC:8000`.

## Firewall

Ejecuta PowerShell como administrador:

```powershell
New-NetFirewallRule -DisplayName "SCSP Inventario 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
```

## IP fija

Recomendado: reservar la IP de la PC principal en el router. Alternativa: configurar IP fija en Windows.

Para ver la IP actual:

```powershell
ipconfig
```

## Inicio automatico

Activa Docker Desktop al iniciar sesion. Luego crea una tarea programada para levantar SCSP:

```powershell
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"C:\SCSP\scripts\start-scsp.ps1`""
$Trigger = New-ScheduledTaskTrigger -AtLogOn
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName "SCSP Inventario" -Action $Action -Trigger $Trigger -Settings $Settings
```

Ajusta `C:\SCSP` si usas otra ruta.

## Respaldo

Para crear un respaldo manual:

```powershell
docker compose exec web python manage.py backup_db
```

Los archivos quedan en `backups`.
