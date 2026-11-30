/* Run browser checks sequentially: the local matting service shares its memory/cache. */
const {spawnSync}=require('node:child_process'),path=require('node:path');
const root=path.resolve(__dirname,'..'),pythonIndex=process.argv.indexOf('--python'),python=pythonIndex>=0?process.argv[pythonIndex+1]:'python';
const scripts=['tests/test_selection_regions.cjs','reference/check_compact_workbench.cjs','tests/test_range_geometry.cjs','reference/check_range_tools.cjs','tests/test_seam_geometry.cjs','reference/check_frontend_corner_flow.cjs','reference/check_frontend_seam.cjs','reference/check_frontend_seam_repair.cjs','reference/check_frontend_linearize.cjs','reference/check_frontend_strokes.cjs','reference/check_frontend_real.cjs','reference/check_psd_union.cjs','reference/check_frontend_sparse_acceptance.cjs'];
for(const script of scripts){const result=spawnSync(process.execPath,[script],{cwd:root,stdio:'inherit'});if(result.status!==0)process.exit(result.status||1)}
const result=spawnSync(python,['tools/verify_frontend_sparse_export.py'],{cwd:root,stdio:'inherit'});if(result.status!==0)process.exit(result.status||1);
console.log('FRONTEND SPARSE-CORNER ACCEPTANCE PASSED');
