#!/usr/bin/env python3
"""
Build script for creating macOS app bundle for Rama Hugging Face Downloader.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path


def create_icns(icon_path: Path, output_path: Path):
    """Convert PNG to ICNS format using sips."""
    if not icon_path.exists():
        print(f"Warning: Icon file not found at {icon_path}")
        return False
    
    try:
        # Create iconset directory
        iconset_path = output_path.parent / "AppIcon.iconset"
        iconset_path.mkdir(exist_ok=True)
        
        # Generate different sizes
        sizes = [16, 32, 64, 128, 256, 512, 1024]
        for size in sizes:
            # Regular and @2x versions
            for scale in [1, 2]:
                actual_size = size * scale
                output_file = iconset_path / f"icon_{size}x{size}@{scale}x.png"
                subprocess.run([
                    "sips", "-z", str(actual_size), str(actual_size),
                    str(icon_path), "--out", str(output_file)
                ], check=True, capture_output=True)
        
        # Convert to ICNS
        subprocess.run([
            "iconutil", "-c", "icns", str(iconset_path), "-o", str(output_path)
        ], check=True, capture_output=True)
        
        # Clean up iconset
        shutil.rmtree(iconset_path)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error creating ICNS: {e}")
        return False


def create_plist(plist_path: Path, bundle_id: str, app_name: str):
    """Create Info.plist for the app bundle."""
    plist_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>{app_name.replace(' ', '')}</string>
    <key>CFBundleIdentifier</key>
    <string>{bundle_id}</string>
    <key>CFBundleName</key>
    <string>{app_name}</string>
    <key>CFBundleDisplayName</key>
    <string>{app_name}</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSMinimumSystemVersion</key>
    <string>10.15</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSRequiresAquaSystemAppearance</key>
    <false/>
</dict>
</plist>
"""
    plist_path.write_text(plist_content)


def build_app(bundle_id: str = "com.ramahfd.rama"):
    """Build the macOS app bundle."""
    project_dir = Path(__file__).parent
    app_name = "Rama Hugging Face Downloader"
    app_executable = app_name.replace(" ", "")
    
    # App bundle structure
    app_bundle = project_dir / f"{app_name}.app"
    contents_dir = app_bundle / "Contents"
    macos_dir = contents_dir / "MacOS"
    resources_dir = contents_dir / "Resources"
    
    # Remove existing app if present
    if app_bundle.exists():
        shutil.rmtree(app_bundle)
    
    # Create directory structure
    macos_dir.mkdir(parents=True)
    resources_dir.mkdir(parents=True)
    
    # Copy Python files
    for py_file in project_dir.glob("*.py"):
        if py_file.name != "build_app.py":
            shutil.copy2(py_file, macos_dir / py_file.name)
    
    # Copy icon if exists
    icon_png = project_dir / "assets" / "app_icon.png"
    icon_icns = resources_dir / "AppIcon.icns"
    
    if icon_png.exists():
        print(f"Converting icon from {icon_png}...")
        if create_icns(icon_png, icon_icns):
            print("Icon created successfully")
    else:
        print(f"Warning: Icon not found at {icon_png}")
        # Copy placeholder if available
        icon_icns_placeholder = project_dir / "assets" / "app_icon.icns"
        if icon_icns_placeholder.exists():
            shutil.copy2(icon_icns_placeholder, icon_icns)
    
    # Create Info.plist
    create_plist(contents_dir / "Info.plist", bundle_id, app_name)
    
    # Create the main executable wrapper
    wrapper_script = f"""#!/bin/bash
cd "$(dirname "$0")"
python3 main.py
"""
    wrapper_path = macos_dir / app_executable
    wrapper_path.write_text(wrapper_script)
    wrapper_path.chmod(0o755)
    
    print(f"App bundle created at: {app_bundle}")
    print(f"Bundle ID: {bundle_id}")
    print(f"To run: open '{app_bundle}'")


if __name__ == "__main__":
    build_app()
