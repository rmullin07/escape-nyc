import unreal
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
d = len(unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()) + len(unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages())
if d == 0:
    unreal.SystemLibrary.quit_editor()
'unsaved packages: %d' % d
