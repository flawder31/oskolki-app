// One classic script preserves the shared globals used by the existing UI.
import {readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {transformSync} from 'esbuild';

const output = process.argv[2];
const files = ['pages-preview.js', 'app.js', 'social-ui.js', 'pilot.js', 'bootstrap.js'];
const source = files.map(name => readFileSync(join(output, 'static', name), 'utf8')).join('\n;\n');
const result = transformSync(source, {target: 'safari12', charset: 'utf8', legalComments: 'none'});
writeFileSync(join(output, 'static', 'preview-client.js'), result.code);
