import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { Observable, Subject } from 'rxjs';
import { GeoJSONSource, Map, setWorkerUrl } from 'maplibre-gl';

import { MapCanvas } from './map-canvas';
import { PoiService } from '../../data-access/poi.service';
import { Accessibility } from '../../../../core/accessibility/accessibility.service';
import type { FeatureCategory } from '../../../../shared/poi/feature-category';
import type { PoiFeatureCollection } from '../../data-access/poi.types';

vi.mock('maplibre-gl', () => ({
  Map: vi.fn(),
  setWorkerUrl: vi.fn(),
  GeoJSONSource: class {
    setData = vi.fn().mockResolvedValue(undefined);
  },
}));

describe('MapCanvas', () => {
  let fixture: ComponentFixture<MapCanvas>;
  interface ClickEvent {
    features?: { properties?: Record<string, unknown> }[];
    sourceId?: string;
    isSourceLoaded?: boolean;
  }
  let events: Record<string, (event?: ClickEvent) => void>;
  let source: GeoJSONSource;
  const preferences = vi.fn(() => ({ reducedMotion: false }));
  const getWithin = vi.fn<PoiService['getWithin']>();
  const map = {
    on: vi.fn(),
    once: vi.fn(),
    addSource: vi.fn(),
    addLayer: vi.fn(),
    getSource: vi.fn(),
    getLayer: vi.fn(),
    moveLayer: vi.fn(),
    setPaintProperty: vi.fn(),
    setFilter: vi.fn(),
    isSourceLoaded: vi.fn(() => false),
    triggerRepaint: vi.fn(),
    flyTo: vi.fn(),
    jumpTo: vi.fn(),
    cameraForBounds: vi.fn(() => ({ center: [-81.55, 12.95], zoom: 7, bearing: 0, pitch: 0 })),
    setMaxBounds: vi.fn(),
    stop: vi.fn(),
    isMoving: vi.fn(() => false),
    getContainer: vi.fn(() => ({ clientWidth: 800, clientHeight: 600 })),
    getCenter: vi.fn(() => ({ lng: -74.07, lat: 4.71 })),
    getZoom: vi.fn(() => 5),
    getBearing: vi.fn(() => 0),
    getPitch: vi.fn(() => 0),
    getStyle: vi.fn(() => ({ version: 8, sources: {}, layers: [] as { id: string; type: string; 'source-layer'?: string; filter?: unknown[] }[] })),
    setStyle: vi.fn(),
    off: vi.fn(),
    getBounds: vi.fn(() => ({
      getWest: () => -74.2,
      getSouth: () => 4.5,
      getEast: () => -73.9,
      getNorth: () => 4.8,
    })),
    remove: vi.fn(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
    map.getStyle.mockReturnValue({ version: 8, sources: {}, layers: [] });
    map.getLayer.mockReturnValue(undefined);
    map.isSourceLoaded.mockReturnValue(false);
    preferences.mockReturnValue({ reducedMotion: false });
    events = {};
    map.once.mockImplementation((event: string, callback: (event?: ClickEvent) => void) => { events['once:' + event] = callback; });
    source = Object.create(GeoJSONSource.prototype) as GeoJSONSource;
    source.setData = vi.fn().mockResolvedValue(undefined);
    map.on.mockImplementation(
      (
        event: string,
        layerOrCallback: string | ((event?: ClickEvent) => void),
        callback?: (event?: ClickEvent) => void,
      ) => {
        events[event] = typeof layerOrCallback === 'function' ? layerOrCallback : callback!;
      },
    );
    map.getSource.mockReturnValue(undefined);
    map.addSource.mockImplementation((id: string) => {
      if (id === 'pois') map.getSource.mockImplementation((name: string) => name === 'pois' ? source : undefined);
    });
    vi.mocked(Map).mockImplementation(function () {
      return map as unknown as Map;
    });
    getWithin.mockReturnValue(new Subject<PoiFeatureCollection>());
    TestBed.configureTestingModule({
      imports: [MapCanvas],
      providers: [{ provide: PoiService, useValue: { getWithin } }, { provide: Accessibility, useValue: { preferences } }],
    });
  });

  function render(): void {
    fixture = TestBed.createComponent(MapCanvas);
    fixture.detectChanges();
  }

  it('reports a rate-limited viewport request and clears the notice after a successful retry', () => {
    const limited = new Subject<PoiFeatureCollection>();
    const retried = new Subject<PoiFeatureCollection>();
    getWithin.mockReturnValueOnce(limited).mockReturnValueOnce(retried);
    render();
    events['load']();

    limited.error(new HttpErrorResponse({ status: 429 }));
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Too many map requests');

    const retry: HTMLButtonElement = fixture.nativeElement.querySelector('button');
    retry.click();
    expect(getWithin).toHaveBeenCalledTimes(2);

    retried.next({ type: 'FeatureCollection', features: [] });
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Too many map requests');
  });

  it('should initialize the POI source and layer on load and display fetched POIs', () => {
    const response = new Subject<PoiFeatureCollection>();
    getWithin.mockReturnValue(response);
    render();

    events['moveend']();
    expect(getWithin).not.toHaveBeenCalled();
    events['load']();

    expect(setWorkerUrl).toHaveBeenCalledWith('/maplibre/maplibre-gl-worker.mjs');
    expect(Map).toHaveBeenCalledWith(expect.objectContaining({
      bounds: [[-79.2, -4.3], [-66.8, 12.6]],
      fitBoundsOptions: { padding: 32 },
      maxBounds: [[-91, -14], [-55, 22]],
      renderWorldCopies: false,
    }));
    expect(map.addSource).toHaveBeenCalledWith('pois', {
      type: 'geojson',
      data: { type: 'FeatureCollection', features: [] },
    });
    expect(map.addLayer).toHaveBeenCalledWith(
      expect.objectContaining({
        id: 'poi-points',
        type: 'circle',
        source: 'pois',
      }),
    );
    expect(getWithin).toHaveBeenCalledExactlyOnceWith([-74.2, 4.5, -73.9, 4.8], []);
    const collection: PoiFeatureCollection = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          id: 'N/123',
          geometry: { type: 'Point', coordinates: [-74.07, 4.6] },
          properties: {
            name: 'Museo',
            category: 'museums_culture',
            categories: ['museums_culture'],
            subcategory: 'museum',
          },
        },
      ],
    };
    response.next(collection);
    expect(source.setData).toHaveBeenCalledExactlyOnceWith({
      ...collection,
      features: [
        {
          ...collection.features[0],
          properties: { ...collection.features[0].properties, poiId: 'N/123' },
        },
      ],
    });
    expect(collection.features[0].properties).not.toHaveProperty('poiId');
  });

  it('should use the latest categories on load without requesting POIs before the source exists', () => {
    fixture = TestBed.createComponent(MapCanvas);
    fixture.componentRef.setInput('categories', ['museums_culture']);
    fixture.detectChanges();
    const categories: FeatureCategory[] = ['nature', 'viewpoints'];
    fixture.componentRef.setInput('categories', categories);
    fixture.detectChanges();

    expect(getWithin).not.toHaveBeenCalled();

    events['load']();

    expect(getWithin).toHaveBeenCalledExactlyOnceWith([-74.2, 4.5, -73.9, 4.8], categories);
  });

  it('should reload on category changes, cancel stale requests and preserve filters on movement', () => {
    const unfiltered = new Subject<PoiFeatureCollection>();
    const filtered = new Subject<PoiFeatureCollection>();
    const moved = new Subject<PoiFeatureCollection>();
    const cleared = new Subject<PoiFeatureCollection>();
    getWithin
      .mockReturnValueOnce(unfiltered)
      .mockReturnValueOnce(filtered)
      .mockReturnValueOnce(moved)
      .mockReturnValueOnce(cleared);
    render();
    events['load']();
    expect(unfiltered.observed).toBe(true);

    const categories: FeatureCategory[] = ['museums_culture', 'nature'];
    fixture.componentRef.setInput('categories', categories);
    fixture.detectChanges();

    expect(unfiltered.observed).toBe(false);
    expect(filtered.observed).toBe(true);
    expect(getWithin).toHaveBeenCalledTimes(2);
    expect(getWithin).toHaveBeenLastCalledWith([-74.2, 4.5, -73.9, 4.8], categories);

    events['moveend']();

    expect(filtered.observed).toBe(false);
    expect(moved.observed).toBe(true);
    expect(getWithin).toHaveBeenCalledTimes(3);
    expect(getWithin).toHaveBeenLastCalledWith([-74.2, 4.5, -73.9, 4.8], categories);

    fixture.componentRef.setInput('categories', []);
    fixture.detectChanges();

    expect(moved.observed).toBe(false);
    expect(cleared.observed).toBe(true);
    expect(getWithin).toHaveBeenCalledTimes(4);
    expect(getWithin).toHaveBeenLastCalledWith([-74.2, 4.5, -73.9, 4.8], []);

    unfiltered.next({ type: 'FeatureCollection', features: [] });
    filtered.next({ type: 'FeatureCollection', features: [] });
    moved.next({ type: 'FeatureCollection', features: [] });
    expect(source.setData).not.toHaveBeenCalled();
    cleared.next({ type: 'FeatureCollection', features: [] });
    expect(source.setData).toHaveBeenCalledExactlyOnceWith({
      type: 'FeatureCollection',
      features: [],
    });
  });

  it('should emit the clicked POI identity and summary', () => {
    render();
    const selected = vi.fn();
    fixture.componentInstance.poiSelected.subscribe(selected);
    events['load']();

    expect(map.on).toHaveBeenCalledWith('click', 'poi-points', expect.any(Function));
    events['click']({
      features: [{ properties: { poiId: 'N/123', name: 'Museo', category: 'museums_culture' } }],
    });

    expect(selected).toHaveBeenCalledExactlyOnceWith({
      id: 'N/123',
      name: 'Museo',
      category: 'museums_culture',
    });
  });

  it('should ignore clicks without a valid POI identity', () => {
    render();
    const selected = vi.fn();
    fixture.componentInstance.poiSelected.subscribe(selected);
    events['load']();

    for (const event of [
      {},
      { features: [] },
      { features: [{}] },
      { features: [{ properties: {} }] },
      { features: [{ properties: { poiId: 123 } }] },
    ]) {
      events['click'](event);
    }

    expect(selected).not.toHaveBeenCalled();
  });

  it('should cancel stale requests on movement and release resources on destruction', () => {
    const cancel = vi.fn();
    getWithin.mockReturnValue(new Observable(() => cancel));
    render();
    events['load']();
    events['moveend']();

    expect(cancel).toHaveBeenCalledTimes(1);
    expect(getWithin).toHaveBeenCalledTimes(2);
    fixture.destroy();
    expect(cancel).toHaveBeenCalledTimes(2);
    expect(map.remove).toHaveBeenCalledOnce();
  });

  it('filters place labels to Colombia while preserving the original filter', () => {
    const existing = ['==', ['get', 'class'], 'city'];
    map.getStyle.mockReturnValue({ version: 8, sources: {}, layers: [
      { id: 'cities', type: 'symbol', 'source-layer': 'place', filter: existing },
      { id: 'roads', type: 'symbol', 'source-layer': 'transportation_name' },
    ] });
    render();
    events['load']();
    expect(map.setFilter).toHaveBeenCalledOnce();
    expect(map.setFilter).toHaveBeenCalledWith('cities', ['all', existing,
      ['within', expect.objectContaining({ type: 'MultiPolygon' })]]);
  });

  it('converts legacy place filters before applying the geographic filter', () => {
    map.getStyle.mockReturnValue({ version: 8, sources: {}, layers: [
      { id: 'places', type: 'symbol', 'source-layer': 'place',
        filter: ['all', ['==', '$type', 'Point'], ['!in', 'class', 'city', 'town']] },
    ] });
    render();
    events['load']();
    const filter = map.setFilter.mock.calls[0][1];
    expect(JSON.stringify(filter)).toContain('geometry-type');
    expect(JSON.stringify(filter)).toContain('within');
  });

  it('keeps the map hidden until the country mask is loaded and rendered', () => {
    render();
    expect(fixture.nativeElement.querySelector('[role="status"]').getAttribute('aria-label')).toBe('Loading map');
    expect(fixture.nativeElement.querySelector('tui-loader')).not.toBeNull();
    events['load']();
    expect(fixture.componentInstance['mapVisible']()).toBe(false);
    map.getLayer.mockImplementation((id: string) => id === 'neighboring-land' ? {} : undefined);
    events['sourcedata']({ sourceId: 'country-boundaries', isSourceLoaded: true });
    expect(map.triggerRepaint).toHaveBeenCalled();
    expect(fixture.componentInstance['mapVisible']()).toBe(false);
    events['once:render']();
    expect(fixture.componentInstance['mapVisible']()).toBe(true);
  });

  it('adds neighboring land and the Colombian outline above the basemap', () => {
    render();
    events['load']();
    expect(map.addSource).toHaveBeenCalledWith('country-boundaries', expect.objectContaining({
      data: '/map/colombia-region.geojson',
    }));
    expect(map.addLayer).toHaveBeenCalledWith(expect.objectContaining({
      id: 'neighboring-land', filter: ['==', ['get', 'colombia'], false],
    }));
    expect(map.addLayer).toHaveBeenCalledWith(expect.objectContaining({
      id: 'colombia-border', filter: ['==', ['get', 'colombia'], true],
    }));
  });

  it('flies to the islands before applying their bounds and restores the mainland camera', () => {
    render();
    map.isMoving.mockReturnValue(true);
    fixture.componentInstance.toggleExplorationArea();
    expect(map.setMaxBounds).toHaveBeenLastCalledWith([[-91, -14], [-55, 22]]);
    expect(map.cameraForBounds).toHaveBeenCalledWith([[-81.85, 12.45], [-81.25, 13.45]],
      { padding: 24, bearing: 0, pitch: 0 });
    expect(map.flyTo).toHaveBeenCalledWith({ center: [-81.55, 13], zoom: expect.any(Number), bearing: 0, pitch: 0 });
    expect(map.flyTo.mock.calls[0][0].zoom).toBeGreaterThan(7);
    expect(fixture.componentInstance.islandsActive()).toBe(true);
    events['once:moveend']();
    expect(map.setMaxBounds).toHaveBeenLastCalledWith([[-83, 11.5], [-80.1, 14.5]]);
    preferences.mockReturnValue({ reducedMotion: true });
    fixture.componentInstance.toggleExplorationArea();
    expect(map.setMaxBounds).toHaveBeenLastCalledWith([[-91, -14], [-55, 22]]);
    expect(map.jumpTo).toHaveBeenCalledWith({ center: [-74.07, 4.71], zoom: 5, bearing: 0, pitch: 0 });
    expect(fixture.componentInstance.islandsActive()).toBe(false);
  });

  it('calculates a bounded island arrival zoom for a wide viewport', () => {
    map.getContainer.mockReturnValueOnce({ clientWidth: 2400, clientHeight: 600 });
    map.isMoving.mockReturnValue(true);
    render();
    fixture.componentInstance.toggleExplorationArea();
    const zoom = map.flyTo.mock.calls[0][0].zoom;
    // At this zoom the viewport fits within the longitude span of the islands box.
    expect(512 * 2 ** zoom * (2.9 / 360)).toBeGreaterThanOrEqual(2400);
    events['once:moveend']();
    expect(map.setMaxBounds).toHaveBeenLastCalledWith([[-83, 11.5], [-80.1, 14.5]]);
  });

  it('cancels the previous arrival handler on rapid area changes', () => {
    render();
    map.isMoving.mockReturnValue(true);
    fixture.componentInstance.toggleExplorationArea();
    const previous = events['once:moveend'];
    fixture.componentInstance.toggleExplorationArea();
    expect(map.off).toHaveBeenCalledWith('moveend', previous);
    previous();
    expect(map.setMaxBounds).toHaveBeenLastCalledWith([[-91, -14], [-55, 22]]);
    events['once:moveend']();
    expect(map.setMaxBounds).toHaveBeenLastCalledWith([[-91, -14], [-55, 22]]);
  });

  it('switches styles on the existing map and restores the POI layer', async () => {
    const style = { version: 8, sources: {}, layers: [] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => style }));
    render();
    events['load']();
    const settled = vi.fn();
    fixture.componentInstance.basemapSettled.subscribe(settled);
    fixture.componentRef.setInput('basemap', 'bright');
    fixture.detectChanges();
    await vi.waitFor(() => expect(map.setStyle).toHaveBeenCalledWith(style));
    map.getSource.mockReturnValue(undefined);
    events['style.load']();
    await vi.waitFor(() => expect(settled).toHaveBeenCalledWith({ id: 'bright', success: true }));
    expect(map.addLayer.mock.calls.filter(([layer]) => layer.id === 'neighboring-land')).toHaveLength(2);
    expect(map.addLayer.mock.calls.filter(([layer]) => layer.id === 'colombia-border')).toHaveLength(2);
    expect(Map).toHaveBeenCalledOnce();
    expect(getWithin).toHaveBeenCalledOnce();
    expect(map.on.mock.calls.filter(([event]) => event === 'click')).toHaveLength(1);
    vi.unstubAllGlobals();
  });

  it('reports a failed style request without replacing the working style', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    render();
    events['load']();
    const settled = vi.fn();
    fixture.componentInstance.basemapSettled.subscribe(settled);
    fixture.componentRef.setInput('basemap', 'dark');
    fixture.detectChanges();
    await vi.waitFor(() => expect(settled).toHaveBeenCalledWith({ id: 'liberty', success: false }));
    expect(map.setStyle).not.toHaveBeenCalled();
    error.mockRestore();
    vi.unstubAllGlobals();
  });
  it('should defer map initialization until after rendering', () => {
    fixture = TestBed.createComponent(MapCanvas);

    expect(Map).not.toHaveBeenCalled();
    expect(setWorkerUrl).not.toHaveBeenCalled();
    expect(getWithin).not.toHaveBeenCalled();

    fixture.detectChanges();

    expect(Map).toHaveBeenCalledOnce();
    expect(setWorkerUrl).toHaveBeenCalledWith('/maplibre/maplibre-gl-worker.mjs');
  });
});






