const { _electron } = require('playwright-core')
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process')
const appDir=path.join(process.env.LOCALAPPDATA,'Programs','SQL Monsters')
const root=path.join(appDir,'resources','app')
const profileDir=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'sql-journal-'))
execFileSync(path.join(appDir,'resources','python','python.exe'),['-c',`import sys
sys.path.insert(0,sys.argv[1])
from tools.engine import *
from desktop.activities import flags, remember
db=connect(Path(sys.argv[2])/'Test')
flags(db)
for key in ('rescued','scouted_limit'):remember(db,key)
for m in sorted(data('missions')+data('reviews'),key=lambda m:m['chapter']):
 k=m['id']
 if k=='M10':break
 assert attempt(db,k,m.get('answer') or data('answers')[k])[0]
db.close()`,root,path.join(profileDir,'profiles')])
;(async()=>{
const app=await _electron.launch({executablePath:process.env.SQL_EXE||path.join(appDir,'SQL Monsters.exe'),args:['--user-data-dir='+profileDir,'--disable-gpu'],timeout:30000})
try{
 const page=await app.firstWindow()
 page.setDefaultTimeout(10000)
 page.on('pageerror',err=>console.error(err))
 const button=name=>page.getByRole('button',{name,exact:true})
 if(process.env.SQL_EXE) await page.getByText('Версия 0.1.2',{exact:true}).waitFor()
 await button('Играть').click()
 await page.locator('.profiles button').filter({hasText:'Test'}).click()
 await button('Взяться за поручение').click()
 const journal=button('Журнал наблюдений')
 const input=page.locator('#sql')
 for(let i=0;i<6;i++){
  const draft='SELECT * FROM observations LIMIT '+(i+1)
  await input.fill(draft)
  await button('Предпросмотр без сохранения').click()
  await page.locator('.result tbody tr').nth(i).waitFor()
  await page.locator('.editor > details > summary').click()
  await page.locator('.editor > details > summary').click()
  assert.equal(await journal.count(),1)
  await journal.click()
  await page.locator('.editor .workshop tbody tr').nth(35).waitFor()
  assert.equal(await page.locator('.editor .workshop tbody tr').count(),36)
  if(process.env.SQL_EXE){
   await input.fill(draft+' ')
   await input.fill(draft)
   await button('Сдать запрос').click()
   await button('Сдать запрос').isEnabled()
   await page.locator('.editor .workshop tbody tr').nth(35).waitFor()
   assert.equal(await journal.count(),1)
  }
  await journal.click()
  await page.locator('.editor .workshop tbody').waitFor({state:'detached'})
  assert.equal(await input.inputValue(),draft)
  assert.equal(await journal.count(),1)
 }
 console.log('M10 Windows: six cycles passed; one button and 36 rows')
}finally{await app.close()}
})().catch(err=>{console.error(err);process.exitCode=1})
