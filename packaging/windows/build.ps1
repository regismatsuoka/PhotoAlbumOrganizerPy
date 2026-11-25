$ErrorActionPreference = "Stop"

python -m pip install -e "..\..\[ui]" pyinstaller==6.16.0
python -m PyInstaller --noconfirm --clean "PhotoAlbumOrganizer.spec"
