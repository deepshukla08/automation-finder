// Validate n8n workflow JSON files with n8n's own validator (@n8n/workflow-sdk validateWorkflow), including the
// node parameter schemas shipped in n8n-nodes-base / @n8n/n8n-nodes-langchain (see setup.sh).
//   node check.mjs ../../examples/*.workflow.json
// Strict: a file fails on any error, any warning-level issue (for example INVALID_PARAMETER from the parameter
// schemas), or a node type/version that has no schema in the n8n release unpacked by setup.sh.
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { setSchemaBaseDirs, validateWorkflow } from '@n8n/workflow-sdk';

const here = dirname(fileURLToPath(import.meta.url));
const defs = process.env.N8N_DEFS_DIR ?? join(here, '.defs');
setSchemaBaseDirs([join(defs, 'n8n-nodes-base'), join(defs, 'n8n-nodes-langchain')]);

const files = process.argv.slice(2);
if (files.length === 0) {
  console.error('usage: node check.mjs <workflow.json>...');
  process.exit(2);
}
let failed = 0;
// validateWorkflow skips nodes it has no schema for, so check that every type+version exists in this n8n release.
function schemaExists(type, version) {
  const [pkg, ...rest] = type.replace(/^@n8n\//, '').split('.');
  const dir = join(defs, pkg, 'nodes', pkg, rest.join('.'));
  const v = `v${String(version).replace('.', '')}`;
  return existsSync(join(dir, `${v}.schema.js`)) || existsSync(join(dir, v, 'index.schema.js'));
}

for (const file of files) {
  const wf = JSON.parse(readFileSync(file, 'utf8'));
  const result = validateWorkflow(wf, { validateSchema: true });
  const errors = result.errors.map((e) => `${e.code} ${e.nodeName ?? ''}: ${e.message}`);
  for (const node of wf.nodes ?? []) {
    if (!schemaExists(node.type, node.typeVersion)) errors.push(`UNKNOWN_NODE_VERSION ${node.name}: ${node.type} v${node.typeVersion}`);
  }
  const warnings = result.warnings.filter((w) => w.severity === 'warning').map((w) => `${w.code} ${w.nodeName ?? ''}: ${w.message}`);
  const ok = result.valid && errors.length === 0 && warnings.length === 0;
  console.log(`${ok ? 'OK  ' : 'FAIL'} ${file}: ${errors.length} errors, ${warnings.length} warnings, ${(wf.nodes ?? []).length} nodes`);
  for (const e of errors) console.log(`  error   ${e}`);
  for (const w of warnings) console.log(`  warning ${w}`);
  if (!ok) failed += 1;
}
process.exit(failed ? 1 : 0);
