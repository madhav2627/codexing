const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const vendorDir = path.join(root, 'app', 'static', 'vendor');

function copyDir(src, dest) {
  fs.mkdirSync(dest, { recursive: true });
  for (const entry of fs.readdirSync(src, { withFileTypes: true })) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      copyDir(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

const monacoSrc = path.join(root, 'node_modules', 'monaco-editor', 'min', 'vs');
const monacoDest = path.join(vendorDir, 'monaco', 'vs');
if (fs.existsSync(monacoSrc)) {
  copyDir(monacoSrc, monacoDest);
  console.log('Copied monaco-editor/min/vs -> app/static/vendor/monaco/vs');
} else {
  console.warn('monaco-editor not found in node_modules');
}

const chartSrc = path.join(root, 'node_modules', 'chart.js', 'dist', 'chart.umd.js');
const chartDest = path.join(vendorDir, 'chartjs', 'chart.umd.js');
if (fs.existsSync(chartSrc)) {
  fs.mkdirSync(path.dirname(chartDest), { recursive: true });
  fs.copyFileSync(chartSrc, chartDest);
  console.log('Copied chart.umd.js -> app/static/vendor/chartjs/chart.umd.js');
} else {
  console.warn('chart.js not found in node_modules');
}
