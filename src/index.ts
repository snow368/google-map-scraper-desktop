import process from 'node:process';

const bootAt = new Date().toISOString();
const env = process.env.NODE_ENV || 'development';

console.log(`[Map Scraper] Booted at ${bootAt} in ${env} mode.`);
console.log('[Map Scraper] Project initialized. Ready for scraper modules.');
