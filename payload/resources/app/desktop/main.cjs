const {app, BrowserWindow, ipcMain, Menu} = require('electron');
const {spawn} = require('node:child_process');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const packagedWindows = app.isPackaged && process.platform === 'win32';
const python = packagedWindows ? path.join(process.resourcesPath,'python','python.exe')
  : process.platform === 'win32' ? 'python' : 'python3';
app.commandLine.appendSwitch('lang','ru');
let window;
let queue = Promise.resolve();
function run(request) {
  return new Promise((resolve) => {
    const child = spawn(python,
      ['-B', '-X', 'utf8', path.join(__dirname,'worker.py'), path.join(app.getPath('userData'),'profiles')],
      {windowsHide:true});
    const failure = {error:'Не удалось запустить локальный исполнитель SQLite.'};
    let output = '';
    child.stdout.on('data', chunk => {output += chunk});
    child.on('error', () => resolve(failure));
    child.stdin.on('error', () => resolve(failure));
    child.on('close', () => {
      try {resolve(JSON.parse(output))} catch {resolve(failure)}
    });
    child.stdin.end(JSON.stringify(request));
  });
}
app.whenReady().then(() => {
  Menu.setApplicationMenu(null);
  const icon=path.join(root,'assets','rosinka.png');
  if(process.platform==='darwin') app.dock.setIcon(icon);
  window = new BrowserWindow({icon,width:1280,height:850,minWidth:760,minHeight:560,title:'SQL Monsters',
    webPreferences:{preload:path.join(__dirname,'preload.cjs'),sandbox:true,contextIsolation:true}});
  window.webContents.setWindowOpenHandler(() => ({action:'deny'}));
  window.webContents.on('will-navigate', event => event.preventDefault());
  ipcMain.handle('expedition', (event, request) => {
    if (event.senderFrame !== window.webContents.mainFrame) return {error:'Нет доступа.'};
    queue = queue.then(() => run(request));
    return queue;
  });
  window.loadFile(path.join(root,'dist','index.html'));
});
app.on('window-all-closed', () => app.quit());
