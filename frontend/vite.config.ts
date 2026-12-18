
import { defineConfig } from 'vite';
import { sveltekit } from '@sveltejs/kit/vite';
import { fileURLToPath } from 'node:url';

export default defineConfig({
    plugins: [sveltekit()],
    resolve: {
        alias: {
            '#lib': fileURLToPath(
                new URL('./src/lib', import.meta.url)
            )
        }
    }
});
