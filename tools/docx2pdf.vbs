Option Explicit
Dim w, doc, src, dst
src = WScript.Arguments(0)
dst = WScript.Arguments(1)
On Error Resume Next
Set w = CreateObject("Word.Application")
If Err.Number <> 0 Then
  WScript.Echo "ERR create: " & Err.Description
  WScript.Quit 1
End If
w.Visible = False
w.DisplayAlerts = 0
Set doc = w.Documents.Open(src, False, True, False)
If Err.Number <> 0 Then
  WScript.Echo "ERR open: " & Err.Description
  w.Quit
  WScript.Quit 2
End If
doc.SaveAs2 dst, 17
If Err.Number <> 0 Then
  WScript.Echo "ERR save: " & Err.Description
Else
  WScript.Echo "OK"
End If
doc.Close 0
w.Quit
