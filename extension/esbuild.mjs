import * as esbuild from 'esbuild';

const production = process.argv.includes('--production');
const watch = process.argv.includes('--watch');
const integration = process.argv.includes('--integration');

const context = await esbuild.context({
  bundle: true,
  entryPoints: integration
    ? { extension: 'src/extension.ts', 'test/integration': 'src/test/integration/index.ts' }
    : { extension: 'src/extension.ts' },
  external: ['vscode'],
  format: 'cjs',
  logLevel: 'info',
  minify: production,
  outdir: process.env.YANI_EXTENSION_OUTDIR ?? 'dist',
  platform: 'node',
  sourcemap: production ? false : 'linked',
  target: 'node20'
});

if (watch) {
  await context.watch();
  console.log('Watching the Yani AI extension sources...');
} else {
  await context.rebuild();
  await context.dispose();
}
