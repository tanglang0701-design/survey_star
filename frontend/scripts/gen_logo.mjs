import fs from 'node:fs'
import path from 'node:path'
import { Resvg } from '@resvg/resvg-js'

const svgPath = path.resolve('src/assets/logo.svg')
const svg = fs.readFileSync(svgPath, 'utf-8')
for (const size of [512, 192, 64]) {
  const resvg = new Resvg(svg, { fitTo: { mode: 'width', value: size }, background: 'rgba(0,0,0,0)' })
  const png = resvg.render().asPng()
  const name = size === 512 ? 'logo.png' : `logo-${size}.png`
  fs.writeFileSync(path.resolve('public', name), png)
  console.log('generated', name, png.length, 'bytes')
}
