// Public build-time setting, compiled into the installed app.
declare const COLMAPS_API_URL: string;

export const environment = {
  mobile: true,
  production: true,
  apiUrl: typeof COLMAPS_API_URL === 'string' ? COLMAPS_API_URL : 'https://colmaps.com/api',
} as const;
