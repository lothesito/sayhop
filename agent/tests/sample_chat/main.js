// An invented chat, made with the same thing as many real ones (Electron). SENT is the file with what was really sent.
const { app, BrowserWindow, ipcMain } = require('electron'),
  fs = require('fs');
app.whenReady().then(() => {
  const w = new BrowserWindow({
    width: 1200,
    height: 800,
    title: 'Chat del trabajo',
    webPreferences: { nodeIntegration: true, contextIsolation: false },
  });
  w.setMenu(null);
  w.loadFile('index.html');
  ipcMain.on('sent', (_, m) => fs.appendFileSync(process.env.SENT || '/dev/null', JSON.stringify({ ...m, t: Date.now() / 1000 }) + '\n'));
});
app.on('window-all-closed', () => app.quit());
