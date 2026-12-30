// Expose only the existing public dashboard. Keep pilot exports outside this folder.
import {cpSync, mkdirSync, rmSync} from 'node:fs'
const root = new URL('../', import.meta.url)
const dest = new URL('out/static/', import.meta.url)
rmSync(dest, {recursive:true, force:true})
mkdirSync(dest, {recursive:true})
for (const name of ['index.html','profiles.js','history.js','data.json','history']) {
  cpSync(new URL(name,root),new URL(name,dest),{recursive:true})
}
