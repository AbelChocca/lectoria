import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const apiSource = readFileSync(
  new URL('../src/services/api.js', import.meta.url),
  'utf8'
);
const appSource = readFileSync(
  new URL('../src/App.jsx', import.meta.url),
  'utf8'
);
const uploadSource = readFileSync(
  new URL('../src/components/MultimodalUpload.jsx', import.meta.url),
  'utf8'
);
const worksheetPanelSource = readFileSync(
  new URL('../src/components/WorksheetPanel.jsx', import.meta.url),
  'utf8'
);

test('configures per-operation timeouts without automatic POST retries', () => {
  assert.match(apiSource, /timeout:\s*10000/);
  assert.match(apiSource, /apiClient\.post\('\/assessments'[\s\S]*?timeout:\s*90000/);
  assert.match(
    apiSource,
    /apiClient\.post\(\s*`\/assessments\/\$\{assessmentId\}\/worksheet`[\s\S]*?timeout:\s*130000/
  );
  assert.match(
    apiSource,
    /apiClient\.get\(\s*`\/worksheets\/\$\{worksheetId\}\/download`[\s\S]*?timeout:\s*30000/
  );
  assert.doesNotMatch(apiSource, /axios-retry|retryDelay|retries\s*:/);
});

test('protects forms against double submit and checks status on timeout', () => {
  assert.match(uploadSource, /disabled=\{isSubmitting\}/);
  assert.match(
    worksheetPanelSource,
    /disabled=\{!canGenerate \|\| isGenerating\}/
  );
  assert.match(
    worksheetPanelSource,
    /disabled=\{ws\.status !== 'ready' \|\| isDownloading\}/
  );
  assert.match(appSource, /isTimeoutError\(err\)/);
  assert.match(appSource, /getStudentHistory\(selectedStudentId\)/);
});
