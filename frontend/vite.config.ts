
import { defineConfig } from 'vite';
import { sveltekit } from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-static';
import { fileURLToPath } from 'node:url';

export default defineConfig(({ command }) => ({
    plugins: [
        sveltekit({
            adapter: adapter({
                fallback: '404.html'
            }),
            paths: {
                base: command === 'serve' ? '' : '/PIU-SCADA'
            }
        })
    ],
    resolve: {
        alias: {
            '#lib': fileURLToPath(
                new URL('./src/lib', import.meta.url)
            )
        }
    }
}));
