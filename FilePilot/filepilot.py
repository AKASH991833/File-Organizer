import os,sys,json,queue,threading,time
from pathlib import Path
from collections import Counter
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QFrame,QHBoxLayout,QVBoxLayout,QLabel,
 QPushButton,QFileDialog,QLineEdit,QComboBox,QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox,
 QDialog,QDialogButtonBox,QPlainTextEdit,QCheckBox,QAbstractItemView)
from PySide6.QtGui import QFont,QColor,QDesktopServices,QIcon,QPixmap,QPainter,QPolygon
from PySide6.QtCore import Qt,QTimer,QUrl,QPoint,QStandardPaths
from engine import History,scan,size,rules,check_root

STYLE="""
QWidget {font:10pt 'Segoe UI';color:#1b3145;background:#f5f7fb;}
QFrame#side, QFrame#side QLabel {background:#102439;color:#f5fcff;}
QFrame#side QPushButton {text-align:left;padding:11px 14px;background:transparent;color:#bcd1df;border:0;}
QFrame#side QPushButton:checked {background:#244962;color:white;font-weight:bold;}
QFrame#side QPushButton:hover {background:#1d3b53;}
QLabel#brand {font:700 17pt 'Segoe UI';}
QLabel#title {font:700 21pt 'Segoe UI';}
QLabel#sub {color:#61758a;}
QLabel#tiny {font:600 9pt 'Segoe UI';color:#65788b;background:transparent;}
QLabel#metric {font:700 17pt 'Segoe UI';background:transparent;}
QFrame#card {background:white;border:1px solid #dee6ef;border-radius:12px;}
QPushButton,QLineEdit,QPlainTextEdit,QComboBox {background:white;border:1px solid #d6e0ea;border-radius:7px;padding:8px 11px;}
QPushButton {font-weight:600;}
QPushButton:hover {background:#e6f2f6;}
QPushButton#go {background:#007969;color:white;border:1px solid #007969;}
QPushButton#go:hover {background:#006254;}
QPushButton:disabled,QPushButton#go:disabled {background:#dce5ec;border-color:#dce5ec;color:#718493;}
QTableWidget {background:white;alternate-background-color:#f8fbfd;gridline-color:transparent;border:1px solid #dfe7ef;border-radius:9px;selection-background-color:#d9f2ed;selection-color:#083d39;}
QHeaderView::section {background:#eaf0f6;border:none;padding:9px;color:#4b6277;font:600 9pt 'Segoe UI';}
QTableWidget::item {padding:5px;}
QCheckBox {padding:4px;}
"""
DARK=STYLE
for old,new in (('#1b3145','#e3edf8'),('#f5f7fb','#101c2c'),('#61758a','#b6c7d8'),('#65788b','#a4bbd0'),
                ('background:white','background:#182a40'),('#dee6ef','#30465f'),('#d6e0ea','#38506b'),
                ('#e6f2f6','#234459'),('#dce5ec','#233649'),('#f8fbfd','#1a3049'),('#dfe7ef','#31455c'),
                ('#d9f2ed','#24504e'),('#083d39','#eafffe'),('#eaf0f6','#243a53'),('#4b6277','#cfdded')):
    DARK=DARK.replace(old,new)
DARK+='QComboBox QAbstractItemView {background:#162c44;color:white;}'
HI=['फ़ाइलें व्यवस्थित करें','डुप्लिकेट','नाम बदलें','स्टोरेज','वापस लाएँ']
GUIDE=['पहले नई जगह जाँचें, फिर फ़ाइलें चुनें। मूल फ़ाइलें चुने हुए फ़ोल्डर से हटकर नई जगह जाएँगी।',
       'समान फ़ाइलों में पहला नाम सुरक्षित रहेगा। बाकी चुनी हुई कॉपियाँ समीक्षा फ़ोल्डर में जाएँगी।',
       'नया नाम लिखकर Enter दबाएँ। फ़ाइल का अंतिम एक्सटेंशन नहीं बदलेगा।',
       'सबसे बड़ी फ़ाइलें पहले हैं। अंदर के फ़ोल्डर और छोड़ी गई फ़ाइलें इस हिसाब में शामिल नहीं हैं।',
       'वापस लाने के लिए फ़ाइलें चुनें। बदली हुई फ़ाइल या पहले से भरे नाम को ऐप छोड़ देगा।']

def icon():
    pix=QPixmap(64,64);pix.fill(Qt.transparent);p=QPainter(pix);p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen);p.setBrush(QColor('#14b5a1'));p.drawRoundedRect(1,1,62,62,15,15)
    p.setBrush(QColor('white'));p.drawPolygon(QPolygon([QPoint(x,y) for x,y in [(9,29),(54,10),(37,55),(30,36),(44,20),(25,33)]]));p.end()
    return QIcon(pix)
def label(text,name=''):
    w=QLabel(text);w.setTextFormat(Qt.PlainText);w.setObjectName(name);return w
def button(text,fn,name=''):
    w=QPushButton(text);w.clicked.connect(lambda checked=False:fn());w.setObjectName(name);return w
def row(parent):
    layout=QHBoxLayout();layout.setSpacing(10);parent.addLayout(layout);return layout
def download_path():
    return Path(QStandardPaths.writableLocation(QStandardPaths.DownloadLocation))
def report(path,rows,root):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill
    wb=Workbook();ws=wb.active;ws.title='FilePilot'
    ws.append(['File','Category or batch','Size (bytes)','Destination','Status'])
    for item in rows:
        ws.append([str(item.src.relative_to(root)),item.category,item.length,str(item.dst.relative_to(root)),item.note])
        for col in (1,2,4,5):ws.cell(ws.max_row,col).data_type='s'
    for c in ws[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='0A7066')
    for key,width in zip('ABCDE',[40,24,18,55,36]):ws.column_dimensions[key].width=width
    ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
    with open(path,'xb') as f:wb.save(f)
class Window(QMainWindow):
    names=['Organizer','Duplicates','Bulk rename','Storage','Undo history']
    descriptions=['Preview destinations and select files before moving.','Identical content only. Keep the first name alphabetically and review the other copies.',
    'Number files in alphabetical order. Extensions stay unchanged.','Largest recognized files first. Folder totals exclude subfolders and skipped files.',
    'Select individual files or multiple rows from past runs to restore.']
    def __init__(self,root=None,data=None):
        super().__init__()
        self.setWindowTitle('FilePilot Pro');self.setWindowIcon(icon());self.resize(1150,740);self.setMinimumSize(930,570)
        self.data=data or Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        self.data.mkdir(parents=True,exist_ok=True);self.db=self.data/'history.sqlite'
        self.pref=self.data/'settings.json'
        try:self.prefs=json.loads(self.pref.read_text('utf8'))
        except (OSError,ValueError):self.prefs={}
        self.root=root or Path(self.prefs.get('folder',str(download_path())))
        self.jobs=queue.Queue();self.busy=False;self.items=[];self.page=0;self.empty=[];self.skipped=[]
        main=QWidget();self.setCentralWidget(main);wrap=QHBoxLayout(main);wrap.setContentsMargins(0,0,0,0);wrap.setSpacing(0)
        self.side=QFrame();self.side.setObjectName('side');self.side.setFixedWidth(189);wrap.addWidget(self.side)
        bar=QVBoxLayout(self.side);bar.setContentsMargins(15,24,15,20);bar.setSpacing(7)
        brand=row(bar);mark=label('');mark.setPixmap(icon().pixmap(30,30));brand.addWidget(mark);brand.addWidget(label('FilePilot','brand'));brand.addStretch()
        bar.addSpacing(27);self.nav=[]
        for i,name in enumerate(self.names):
            b=button(name,lambda i=i:self.switch(i));b.setCheckable(True);bar.addWidget(b);self.nav.append(b)
        bar.addStretch();bar.addWidget(button('Rules & automation',self.settings));bar.addWidget(button('Open folder',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.root)))))
        bar.addWidget(label('   PRO   /   Offline   •   3.0'))
        self.body=QWidget();wrap.addWidget(self.body,1);body=QVBoxLayout(self.body);body.setContentsMargins(26,21,26,19);body.setSpacing(14)
        top=row(body);self.title=label('','title');top.addWidget(self.title);top.addStretch();top.addWidget(button('Export Excel',self.export))
        self.sub=label('','sub');self.sub.setWordWrap(True);body.addWidget(self.sub)
        loc=row(body);self.path=QLineEdit();self.path.setReadOnly(True);loc.addWidget(self.path,1);loc.addWidget(button('Browse…',self.pick))
        self.sort=QComboBox();self.sort.addItems(['Category','Extension','Year / Month','Size']);self.sort.currentIndexChanged.connect(lambda *_:self.refresh())
        loc.addWidget(self.sort);self.prefix=QLineEdit('File');self.prefix.setMaximumWidth(165);self.prefix.setPlaceholderText('Prefix')
        self.prefix.textChanged.connect(self.invalidate);self.prefix.returnPressed.connect(self.refresh);loc.addWidget(self.prefix)
        loc.addWidget(button('Scan folder',self.refresh,'go'))
        self.metrics=[];cards=row(body)
        for i in range(4):
            card=QFrame();card.setObjectName('card');cards.addWidget(card,1);v=QVBoxLayout(card);v.setContentsMargins(14,11,10,10)
            t=label('','tiny');m=label('—','metric');v.addWidget(t);v.addWidget(m);self.metrics.append((t,m))
        filters=row(body);self.find=QLineEdit();self.find.setPlaceholderText('Search file, category or destination');self.find.textChanged.connect(self.filter);filters.addWidget(self.find,1)
        self.all=button('Select visible',lambda:self.mark(True));self.none=button('Clear',lambda:self.mark(False))
        filters.addWidget(self.all);filters.addWidget(self.none);filters.addWidget(button('Details',self.details))
        self.table=QTableWidget(0,5);self.table.verticalHeader().hide();self.table.setAlternatingRowColors(True);self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setDefaultSectionSize(39);self.table.setWordWrap(False)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        self.table.setColumnWidth(0,41);self.table.setColumnWidth(2,90);self.table.setColumnWidth(4,150)
        for i in (1,3):self.table.horizontalHeader().setSectionResizeMode(i,QHeaderView.Stretch)
        self.table.itemChanged.connect(self.update_action);body.addWidget(self.table,1)
        bottom=row(body);self.status=label('','sub');self.status.setWordWrap(True);bottom.addWidget(self.status,1)
        self.act=button('Review',self.commit,'go');bottom.addWidget(self.act)
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(100)
        self.monitor=QTimer(self);self.monitor.timeout.connect(self.automatic)
        self.setAcceptDrops(True);self.appearance();self.switch(0);self.schedule()
    def appearance(self):
        self.hindi=self.prefs.get('hindi',False)
        self.dark=self.prefs.get('dark',False)
        QApplication.instance().setStyleSheet(DARK if self.dark else STYLE)
        for i,b in enumerate(self.nav):b.setText((HI if self.hindi else self.names)[i])
    def invalidate(self,*a):
        self.items=[];self.table.setRowCount(0);self.act.setEnabled(False);self.status.setText('Scan to refresh the preview.')
    def schedule(self):
        self.monitor.stop()
        n=self.prefs.get('interval',0)
        if n:self.monitor.start(n*1000)
    def automatic(self):
        if self.page==0 and not self.busy and not self.selected() and not QApplication.activeModalWidget():self.refresh()
    def dragEnterEvent(self,e):
        if not self.busy and e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():e.acceptProposedAction()
    def dropEvent(self,e):
        if not self.busy:self.choose(Path(e.mimeData().urls()[0].toLocalFile()))
    def pick(self):
        p=QFileDialog.getExistingDirectory(self,'Choose a folder',str(self.root))
        if p:self.choose(Path(p))
    def choose(self,p):
        try:self.root=check_root(p)
        except Exception as e:return self.error(e)
        self.prefs['folder']=str(self.root);self.save();self.refresh()
    def save(self):
        try:self.pref.write_text(json.dumps(self.prefs),encoding='utf8')
        except OSError as e:self.error(e)
    def switch(self,i):
        self.page=i
        for j,b in enumerate(self.nav):b.setChecked(j==i)
        self.title.setText((HI if self.hindi else self.names)[i]);self.sub.setText((GUIDE if self.hindi else self.descriptions)[i]);self.sort.setVisible(i==0);self.prefix.setVisible(i==2)
        for w in (self.all,self.none,self.act):w.setVisible(i!=3)
        self.find.clear();self.refresh()
    def start(self,fn,finish):
        self.busy=True;self.side.setEnabled(False);self.body.setEnabled(False)
        def worker():
            try:self.jobs.put((finish,fn(),None))
            except Exception as e:self.jobs.put((finish,None,e))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:fn,result,err=self.jobs.get_nowait()
        except queue.Empty:return
        self.busy=False;self.side.setEnabled(True);self.body.setEnabled(True)
        if err:self.invalidate();self.status.setText(str(err));self.error(err)
        else:fn(result)
    def error(self,e):QMessageBox.warning(self,'FilePilot',str(e))
    def refresh(self):
        if self.busy:return
        self.invalidate();self.path.setText(str(self.root));self.status.setText('Reading folder…')
        mode=[self.sort.currentText(),'Duplicates','Rename','Category','History'][self.page]
        args=(self.root,mode,self.prefs.get('rules',''),self.prefs.get('exclude',''),self.prefix.text().strip())
        def read():
            if mode=='History':return History(self.db).history(self.root),[],[]
            return scan(*args)
        if not self.root.is_dir():
            self.status.setText('Browse to select an existing folder.');return
        self.start(read,self.populate)
    def populate(self,data):
        self.items,self.skipped,self.empty=data
        if self.page==3:self.items.sort(key=lambda x:-x.length)
        totals=Counter()
        for x in self.items:totals[x.category]+=x.length
        values=[('FILES',len(self.items)),('TOTAL SIZE',size(sum(totals.values()))),('SKIPPED',len(self.skipped)),('EMPTY FOLDERS',len(self.empty))]
        if self.page==1:values[0]=('EXTRA COPIES',len(self.items));values[1]=('COPY SIZE',size(sum(totals.values())))
        if self.page==4:values[2]=('BLOCKED',sum(x.note!='Restore' for x in self.items));values[3]=('RESTORABLE',sum(x.note=='Restore' for x in self.items))
        for (t,m),(a,b) in zip(self.metrics,values):t.setText(a);m.setText(str(b))
        tb=self.table;tb.blockSignals(True);tb.setHorizontalHeaderLabels(['','File','Size',['Destination','Review location','New name','Category','Restore to'][self.page],['Status','Original to keep','Status','Category total','Status'][self.page]])
        tb.setRowCount(len(self.items))
        for i,x in enumerate(self.items):
            vals=['',str(x.src.relative_to(self.root)),size(x.length),x.category if self.page==3 else str(x.dst.relative_to(self.root)),size(totals[x.category]) if self.page==3 else x.note]
            for j,value in enumerate(vals):
                a=QTableWidgetItem(value);a.setToolTip(value+'\n'+x.category)
                if j==0:
                    if self.page!=3 and (self.page!=4 or x.note=='Restore'):
                        a.setFlags(Qt.ItemIsUserCheckable|Qt.ItemIsEnabled);a.setCheckState(Qt.Unchecked)
                    else:a.setFlags(Qt.NoItemFlags)
                if j==4:a.setForeground(QColor(('#6ae1c6' if self.dark else '#047966') if x.note in ('Ready','Restore') else ('#ffcc80' if self.dark else '#96560a')))
                tb.setItem(i,j,a)
        tb.blockSignals(False);self.filter()
    def filter(self,*args):
        key=self.find.text().casefold()
        for i,r in enumerate(self.items):self.table.setRowHidden(i,key not in (r.src.name+' '+r.category+' '+str(r.dst.relative_to(self.root))).casefold())
        self.update_action()
    def selected(self):
        return [r for i,r in enumerate(self.items) if not self.table.isRowHidden(i) and self.table.item(i,0).checkState()==Qt.Checked]
    def mark(self,on):
        self.table.blockSignals(True)
        for i in range(len(self.items)):
            a=self.table.item(i,0)
            if not self.table.isRowHidden(i) and a.flags()&Qt.ItemIsUserCheckable:a.setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.table.blockSignals(False);self.update_action()
    def update_action(self,*a):
        sel=self.selected();n=len(sel)
        self.act.setEnabled(bool(n));self.act.setText(['Move','Move to review','Rename','Review','Restore'][self.page]+f'  ({n})')
        self.status.setText(('No matching files in this folder.' if not self.items else f'{n} selected   /   {size(sum(r.length for r in sel))}   •   Only visible checked rows are included.') if self.page!=3 else 'Read-only storage report. Open Details for totals.')
    def commit(self):
        rows=self.selected()
        if not rows:return
        msg=QMessageBox(self);msg.setWindowTitle('Confirm changes');msg.setTextFormat(Qt.PlainText)
        msg.setText(f'{self.act.text()} in {self.root}?');msg.setInformativeText('See details for all paths. Existing files will not be overwritten.')
        msg.setDetailedText('\n'.join(f'{x.src}  ->  {x.dst}' for x in rows));msg.setStandardButtons(QMessageBox.Yes|QMessageBox.Cancel);msg.setDefaultButton(QMessageBox.Cancel)
        if msg.exec()!=QMessageBox.Yes:return
        self.status.setText('Checking files and recording changes…')
        def done(result):
            n,issues=result
            QMessageBox.information(self,'Completed',f'{n} completed, {len(issues)} skipped.\n'+'\n'.join(issues[:8]));self.refresh()
        self.start(lambda:History(self.db).apply(self.root,rows),done)
    def details(self):
        totals=Counter()
        for x in self.items:totals[x.category]+=x.length
        dialog=QDialog(self);dialog.setWindowTitle('Scan details');dialog.resize(530,440);layout=QVBoxLayout(dialog)
        view=QPlainTextEdit();view.setReadOnly(True);layout.addWidget(view)
        view.setPlainText('\n'.join([f'{k}: {size(v)}' for k,v in totals.most_common()]+['','Empty folders',*self.empty,'','Skipped / unsupported',*self.skipped]));dialog.exec()
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Save new Excel report','FilePilot.xlsx','Excel (*.xlsx)')
        if not path:return
        try:report(path,[x for i,x in enumerate(self.items) if not self.table.isRowHidden(i)],self.root);self.status.setText('Excel report saved.')
        except FileExistsError:self.error('Choose a new filename. Existing reports are protected.')
        except Exception as e:self.error(e)
    def settings(self):
        d=QDialog(self);d.setWindowTitle('Rules & automation');d.resize(480,410);v=QVBoxLayout(d)
        v.addWidget(label('Category rules • first match wins, one per line'))
        edit=QPlainTextEdit(self.prefs.get('rules',''));edit.setPlaceholderText('Invoice*.pdf=Office\n*BCA*=College\n*.psd=Design');v.addWidget(edit)
        v.addWidget(label('Skip filenames • separate patterns with semicolons'))
        ex=QLineEdit(self.prefs.get('exclude',''));ex.setPlaceholderText('private*;*.iso;important.pdf');v.addWidget(ex)
        v.addWidget(label('Refresh organizer preview while open'))
        interval=QComboBox();interval.addItems(['Manual','Every minute','Every hour','Every 24 hours','Every 7 days']);times=[0,60,3600,86400,604800]
        interval.setCurrentIndex(times.index(self.prefs.get('interval',0)));v.addWidget(interval)
        v.addWidget(label('Refresh pauses when files are selected. Moves always ask first.','sub'))
        dark=QCheckBox('Dark mode');dark.setChecked(self.dark);v.addWidget(dark)
        hindi=QCheckBox('हिंदी  /  Hindi navigation and guidance');hindi.setChecked(self.hindi);v.addWidget(hindi)
        buttons=QDialogButtonBox(QDialogButtonBox.Save|QDialogButtonBox.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);v.addWidget(buttons)
        if d.exec():
            try:rules(edit.toPlainText())
            except ValueError as e:return self.error(e)
            self.prefs.update(rules=edit.toPlainText(),exclude=ex.text(),interval=times[interval.currentIndex()],dark=dark.isChecked(),hindi=hindi.isChecked());self.save();self.appearance();self.schedule();self.switch(self.page)
    def closeEvent(self,event):
        if self.busy:event.ignore();self.status.setText('Please wait for this operation to finish.')
        else:event.accept()

if __name__=='__main__':
    app=QApplication(sys.argv);app.setApplicationName('FilePilot Pro');app.setStyle('Fusion');app.setStyleSheet(STYLE)
    w=Window();w.show();sys.exit(app.exec())
