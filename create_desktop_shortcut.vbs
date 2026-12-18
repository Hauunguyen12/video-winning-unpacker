Set oWS = WScript.CreateObject("WScript.Shell")
Set oFSO = CreateObject("Scripting.FileSystemObject")
sProjectDir = oFSO.GetParentFolderName(WScript.ScriptFullName)
sLinkFile = oWS.SpecialFolders("Desktop") & "\Video Winning Unpacker.lnk"

sTauriRootExe = sProjectDir & "\Video Winning Unpacker.exe"
sTauriBuildExe = sProjectDir & "\src-tauri\target\release\video-winning-unpacker.exe"
sPythonW = sProjectDir & "\.venv\Scripts\pythonw.exe"

Set oLink = oWS.CreateShortcut(sLinkFile)
If oFSO.FileExists(sTauriRootExe) Then
    oLink.TargetPath = sTauriRootExe
    oLink.Arguments = ""
ElseIf oFSO.FileExists(sTauriBuildExe) Then
    oLink.TargetPath = sTauriBuildExe
    oLink.Arguments = ""
ElseIf oFSO.FileExists(sPythonW) Then
    oLink.TargetPath = sPythonW
    oLink.Arguments = "app.py"
Else
    oLink.TargetPath = sProjectDir & "\run_ui.bat"
    oLink.Arguments = ""
End If
oLink.WorkingDirectory = sProjectDir
oLink.IconLocation = sProjectDir & "\web\icon.ico, 0"
oLink.Description = "Video Winning Unpacker v2.4 - Tauri Desktop App"
oLink.Save
WScript.Echo "OK"
