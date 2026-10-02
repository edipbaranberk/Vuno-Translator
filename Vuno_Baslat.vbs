Set fso = CreateObject("Scripting.FileSystemObject")
strDir = fso.GetParentFolderName(WScript.ScriptFullName)
pyw = "pythonw"
If fso.FileExists("C:\Python314\pythonw.exe") Then
    pyw = "C:\Python314\pythonw.exe"
End If
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run """" & pyw & """ """ & strDir & "\main.py""", 0, False
