export const BASEMAPS = [
  { id: 'liberty', label: 'Liberty', url: 'https://tiles.openfreemap.org/styles/liberty' },
  { id: 'bright', label: 'Bright', url: 'https://tiles.openfreemap.org/styles/bright' },
  { id: 'positron', label: 'Positron', url: 'https://tiles.openfreemap.org/styles/positron' },
  {
    id: 'dark',
    label: 'Dark',
    url: 'https://map.actionbound.com/styles/high-contrast-pattern/style.json',
  },
  { id: 'fiord', label: 'Fiord', url: 'https://tiles.openfreemap.org/styles/fiord' },
] as const;

export type BasemapId = (typeof BASEMAPS)[number]['id'];
export const DEFAULT_BASEMAP: BasemapId = 'liberty';
