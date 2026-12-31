// The only executable inputs are the two local, versioned renderer modules.
const fs = require('node:fs');
const {soft3D} = require('../static/naht/soft.js');
const input = fs.readFileSync(0), end = input.indexOf(10);
const recipe = JSON.parse(input.subarray(0, end));
const src = new Uint8Array(input.subarray(end + 1));
const [azimuth, elevation] = recipe.origin;
const output = recipe.derive ? require('./derive.cjs')(src,{azimuth,elevation},recipe.model) : soft3D(null, src, {azimuth, elevation, raster:recipe});
process.stdout.write(Buffer.from(output));
