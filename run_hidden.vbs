Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
appPath = fso.BuildPath(fso.GetParentFolderName(WScript.ScriptFullName), "app.py")
shell.Run "pythonw.exe """ & appPath & """", 0, False
