Set objShell = CreateObject("WScript.Shell")
Set objFSO = CreateObject("Scripting.FileSystemObject")

' Dosyanin bulundugu tam yolu al
strPath = objFSO.GetParentFolderName(WScript.ScriptFullName)

' Python ve Script yollarini en saglam sekilde olustur
strPython = objFSO.BuildPath(strPath, "venv\Scripts\python.exe")
strMain = objFSO.BuildPath(strPath, "main.py")

' Eger dosyalar varsa calistir
If objFSO.FileExists(strPython) And objFSO.FileExists(strMain) Then
    ' Komutu tirnak icine alarak (bosluklu yollar icin) gizlice (0) calistir
    ' python.exe kullaniliyor ki Tkinter penceresi acabilsin (pythonw.exe bazen gizleyebilir)
    strCmd = Chr(34) & strPython & Chr(34) & " " & Chr(34) & strMain & Chr(34)
    objShell.Run strCmd, 0, False
Else
    MsgBox "Hata: venv veya main.py bulunamadi!" & vbCrLf & "Aranan Yol: " & strPath, 16, "Abonelik Takip"
End If