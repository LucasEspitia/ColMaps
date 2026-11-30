import type { LngLatBoundsLike } from 'maplibre-gl';

// Initial view is centered on the mainland, independently of the island shortcut.
export const COLOMBIA_MAINLAND_BOUNDS: LngLatBoundsLike = [
  [-79.2, -4.3],
  [-66.8, 12.6],
];

export const COLOMBIA_MAX_BOUNDS: LngLatBoundsLike = [
  [-91, -14],
  [-55, 22],
];

const ISLANDS_EXTENT = { west: -83, south: 11.5, east: -80.1, north: 14.5 } as const;

export const ISLANDS_MAX_BOUNDS: LngLatBoundsLike = [
  [ISLANDS_EXTENT.west, ISLANDS_EXTENT.south],
  [ISLANDS_EXTENT.east, ISLANDS_EXTENT.north],
];

export const ISLANDS_CENTER: [number, number] = [
  (ISLANDS_EXTENT.west + ISLANDS_EXTENT.east) / 2,
  (ISLANDS_EXTENT.south + ISLANDS_EXTENT.north) / 2,
];

export const ISLANDS_VIEW_BOUNDS: LngLatBoundsLike = [
  [-81.85, 12.45],
  [-81.25, 13.45],
];

// Temporary bounds allow the camera to travel between the two restricted areas.
// Mainland limits include the island area, allowing a continuous flight.
export const TRANSITION_BOUNDS = COLOMBIA_MAX_BOUNDS;

/** Smallest zoom that keeps the viewport inside the islands navigation bounds. */
export function islandsMinimumZoom(width: number, height: number): number {
  const mercatorY = (latitude: number): number => {
    const radians = (latitude * Math.PI) / 180;
    return (1 - Math.log(Math.tan(radians) + 1 / Math.cos(radians)) / Math.PI) / 2;
  };
  const longitudeSpan = (ISLANDS_EXTENT.east - ISLANDS_EXTENT.west) / 360;
  const latitudeSpan = mercatorY(ISLANDS_EXTENT.south) - mercatorY(ISLANDS_EXTENT.north);
  // A small margin prevents rounding from causing a correction after arrival.
  return (
    Math.max(Math.log2(width / (512 * longitudeSpan)), Math.log2(height / (512 * latitudeSpan))) +
    0.02
  );
}
