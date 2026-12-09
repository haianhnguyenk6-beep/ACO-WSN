const fs = require('fs');
const acorn = require('acorn');
const path = require('path');
const root = path.resolve(__dirname, '..');
const js = fs.readFileSync(path.join(root, 'src/office/ui.js'), 'utf8');
const html = fs.readFileSync(path.join(root, 'src/office/index.html'), 'utf8');
acorn.parse(js, {ecmaVersion:5});
console.log('PASS: ui.js parses as ECMAScript 5');
const scripts = Array.from(html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi), m=>m[1]);
for (const script of scripts) {
    if (script.trim()) acorn.parse(script, {ecmaVersion:5});
}
console.log('PASS: inline startup script parses as ECMAScript 5');
