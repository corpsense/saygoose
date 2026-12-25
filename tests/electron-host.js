const {app, BrowserWindow} = require('electron')
const fs = require('fs')
const path = require('path')
const url = process.env.SG_TEST_URL
const profile = path.join(process.env.SG_TEST_TMP,'browser')
const mark = s => fs.appendFileSync(path.join(process.env.SG_TEST_TMP,"stage"),s+" ")
process.on('uncaughtException',e=>{mark("error-"+e.name);process.exit(1)})
mark("init-"+process.versions.electron)
if (!/^http:\/\/127\.0\.0\.1:\d+\/SayGoose-QA-[a-f0-9]+\/$/.test(url) ||
    process.env.RUNNER_ENVIRONMENT !== 'github-hosted' || process.versions.electron !== '45.8.2') {
  throw Error('Disposable localhost fixture required')
}
fs.mkdirSync(profile, {recursive:true})
app.setPath('userData',profile)
let win
app.whenReady().then(async () => {
  win = new BrowserWindow({width:700,height:560,x:20,y:20,frame:false,show:true,
    webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}})
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}))
  win.webContents.on('will-navigate',e=>e.preventDefault())
  win.webContents.session.setPermissionRequestHandler((wc,perm,cb)=>cb(false))
  mark("window")
  win.webContents.on("did-finish-load",()=>mark("loaded"))
  await win.loadURL(url)
  win.show()
  win.focus()
  mark("ready")
}).catch(e=>{mark("launch-"+e.name);app.exit(1)})
app.on('window-all-closed',()=>app.quit())
