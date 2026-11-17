import {test} from 'node:test';
import assert from 'node:assert/strict';
import {batchPath} from './server.mjs';
test('batch traversal and shell payloads rejected',()=>{
 for(const id of ['../production','qa-../../x','C:/users','qa-a;cmd','qa-X','qa-'])assert.throws(()=>batchPath(id));
 assert.ok(batchPath('qa-valid-123').endsWith('qa-valid-123'));
});
