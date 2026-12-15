"""Files shared by both Windows packages. Keep Qt Widgets, SVG and platform plugins."""

from pathlib import Path
from zipfile import ZipFile


def needed(path: str) -> bool:
    if not path.startswith("PySide6/"):
        return True
    relative = path.removeprefix("PySide6/")
    if relative.startswith(
        (
            "qml/",
            "include/",
            "lib/",
            "doc/",
            "glue/",
            "metatypes/",
            "scripts/",
            "typesystems/",
            "plugins/designer/",
            "plugins/qmltooling/",
            "plugins/vectorimageformats/",
        )
    ):
        return False
    if "/" in relative:
        return True
    if relative.endswith((".exe", ".lib", ".pyi")):
        return False
    return not relative.startswith(
        (
            "Qt6Quick",
            "QtQuick",
            "Qt6Qml",
            "QtQml",
            "pyside6qml",
            "Qt6Labs",
            "QtLabs",
            "Qt6Designer",
            "QtDesigner",
            "Qt6Help",
            "QtHelp",
            "Qt6Lottie",
            "QtUiTools",
            "QtOpenGL.pyd",
            "QtOpenGLWidgets.pyd",
        )
    )


def unpack_qt(wheel: Path, site: Path) -> None:
    """Extract the pinned wheel's runtime files into a fresh staging directory."""
    if (site / "PySide6").exists():
        raise FileExistsError("Qt already present")
    with ZipFile(wheel) as package:
        members = []
        for name in package.namelist():
            parts = name.rstrip("/").split("/")
            if (
                len(parts) == 0
                or parts[0] not in {"PySide6", "pyside6_essentials-6.12.1.dist-info"}
                or any(part in {"", ".", ".."} for part in parts)
                or "\\" in name
                or ":" in name
            ):
                raise ValueError("Unexpected Qt wheel layout")
            if needed(name):
                members.append(name)
        package.extractall(site, members)
