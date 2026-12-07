"""Gera o aplicativo desktop do EV3 Controller (funciona offline, sem Python instalado).

    python build.py            gera dist/EV3 Controller/EV3 Controller.exe
    python build.py --atalho   gera e cria um atalho na área de trabalho
    python build.py --instalador   gera também o instalador (um único .exe) em dist/

O instalador precisa do Inno Setup 6: winget install JRSoftware.InnoSetup
O config.json dentro dela pode ser editado para mudar portas dos motores, teclas etc.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

import PyInstaller.__main__

from backend import __version__

ROOT = Path(__file__).resolve().parent
NAME = "EV3 Controller"
DIST = ROOT / "dist" / NAME
EXE = DIST / f"{NAME}.exe"


def build() -> None:
    sep = os.pathsep
    PyInstaller.__main__.run([
        str(ROOT / "app.py"),
        "--name", NAME,
        "--windowed",            # sem janela de terminal
        "--noconfirm",
        "--clean",
        "--icon", str(ROOT / "assets" / "icon.ico"),
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(ROOT / "build"),
        "--specpath", str(ROOT / "build"),
        # Temas do CustomTkinter, ícone da janela e configuração padrão.
        "--collect-data", "customtkinter",
        "--add-data", f"{ROOT / 'assets' / 'icon.ico'}{sep}assets",
        "--add-data", f"{ROOT / 'config.json'}{sep}.",
        "--exclude-module", "pytest",
    ])
    # Cópia editável da configuração ao lado do .exe (tem prioridade sobre a interna).
    shutil.copy2(ROOT / "config.json", DIST / "config.json")
    shutil.copy2(ROOT / "LICENSE", DIST / "LICENSE.txt")  # a licença MIT acompanha as cópias
    print(f"\nPronto: {EXE}")


def create_shortcut() -> None:
    """Cria 'EV3 Controller' na área de trabalho do Windows."""
    script = (
        "$desktop = [Environment]::GetFolderPath('Desktop');"
        f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut(\"$desktop\\{NAME}.lnk\");"
        f"$s.TargetPath = '{EXE}';"
        f"$s.WorkingDirectory = '{DIST}';"
        f"$s.IconLocation = '{EXE},0';"
        "$s.Description = 'Controle do robô LEGO EV3';"
        "$s.Save(); Write-Output \"$desktop\\" + NAME + ".lnk\""
    )
    result = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                            capture_output=True, text=True, check=True)
    print(f"Atalho criado: {result.stdout.strip()}")


def find_inno_setup() -> Path:
    folders = [os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
               str(Path(os.environ["LOCALAPPDATA"]) / "Programs")]
    for folder in filter(None, folders):
        compiler = Path(folder) / "Inno Setup 6" / "ISCC.exe"
        if compiler.exists():
            return compiler
    sys.exit("Inno Setup 6 não encontrado. Instale com: winget install JRSoftware.InnoSetup")


def create_installer() -> None:
    """Empacota dist/EV3 Controller num instalador único (installer.iss)."""
    compiler = find_inno_setup()
    subprocess.run([str(compiler), "/Q", f"/DAppVersion={__version__}", str(ROOT / "installer.iss")], check=True)
    print(f"Instalador: {ROOT / 'dist' / f'EV3-Controller-Instalador-{__version__}.exe'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--atalho", action="store_true", help="cria atalho na área de trabalho")
    parser.add_argument("--instalador", action="store_true", help="gera o instalador para outras máquinas")
    args = parser.parse_args()
    build()
    if args.atalho:
        create_shortcut()
    if args.instalador:
        create_installer()
