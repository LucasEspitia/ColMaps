export const basemapFixtureUrl = 'https://tiles.openfreemap.org/styles/liberty';

export const basemapFixtureResponse = {
  headers: { 'access-control-allow-origin': '*' },
  json: {
    version: 8,
    sources: {},
    layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#e0eef2' } }],
  },
};
