const {app, BrowserWindow} = require('electron')
const fs = require('fs')
const [url, profile] = process.argv.slice(2)
if (!/^http:\/\/127\.0\.0\.1:\d+\/SayGoose-QA-[a-f0-9]+\/$/.test(url) ||
    process.env.RUNNER_ENVIRONMENT !== 'github-hosted' || process.versions.electron !== '45.8.2') {
  throw Error('Disposable localhost fixture required')
}
fs.mkdirSync(profile, {recursive:true})
app.setPath('userData',profile)
let win
app.whenReady().then(async () => {
  win = new BrowserWindow({width:700,height:560,x:20,y:20,frame:false,show:false,
    webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}})
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}))
  win.webContents.on('will-navigate',e=>e.preventDefault())
  win.webContents.session.setPermissionRequestHandler((wc,perm,cb)=>cb(false))
  await win.loadURL(url)
  win.show()
  win.focus()
  win.webContents.focus()
})
app.on('window-all-closed',()=>app.quit())
