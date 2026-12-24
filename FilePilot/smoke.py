from filepilot import *
from PySide6.QtTest import QTest
import tempfile
from openpyxl import load_workbook
app=QApplication([]);app.setStyle('Fusion');app.setStyleSheet(STYLE)
def wait():
    for i in range(600):
        app.processEvents();time.sleep(0.025)
        if not w.busy:return
    raise RuntimeError('UI timeout')
with tempfile.TemporaryDirectory(dir=Path.cwd(),ignore_cleanup_errors=True) as temp:
    root=Path(temp)/'Downloads';root.mkdir()
    for i,n in enumerate(['Annual report.pdf','Beach walk.jpg','Campus notes.docx','Design assets.zip','Expenses.xlsx','Film project.mp4','Invoice April.pdf','Lake sunset.png','Meeting notes.txt','Portfolio.psd','Project data.csv','Road trip.mp3','Setup.msi','Workshop.pdf']):
        (root/n).write_bytes(bytes([i%13])*((i%13+1)*153200))
    (root/'Documents').mkdir();(root/'Documents'/'Annual report.pdf').write_bytes(b'existing')
    (root/'Old exports').mkdir();(root/'music.part').touch()
    w=Window(root,Path(temp)/'data');w.show();wait()
    assert len(w.items)==14
    w.mark(True);w.find.setText('invoice');assert len(w.selected())==1
    w.find.clear();w.mark(False)
    for i in [0,2,5]:w.table.item(i,0).setCheckState(Qt.Checked)
    w.path.setText('Downloads');QTest.qWait(400);assert w.grab().save('FilePilot-Preview.png')
    report(Path(temp)/'report.xlsx',w.items,root);assert load_workbook(Path(temp)/'report.xlsx').active.max_row==15
    for i in [1,2,3,4,0]:
        w.switch(i);wait()
        if i==1:assert len(w.items)==1
    w.prefs.update(dark=True,hindi=True);w.appearance();w.switch(1);wait()
    assert w.title.text()==HI[1] and w.dark
    w.close()
print('GUI, filter selection, tabs, Excel passed')
