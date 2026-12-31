def project_root(path):
    resolved = path.resolve()
    for folder in (resolved, *resolved.parents):
        if (folder / "project.godot").is_file():
            return folder
    return None
