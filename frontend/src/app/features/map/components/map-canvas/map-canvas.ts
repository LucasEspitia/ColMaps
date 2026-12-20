import { PlatformService } from '../../../../core/platform/platform.service';
import {
  afterNextRender,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  NgZone,
  viewChild,
  output,
  input,
  effect,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';

import { GeoJSONSource, Map, setWorkerUrl, type StyleSpecification } from 'maplibre-gl';
import { Subscription } from 'rxjs';
import { TuiLoader } from '@taiga-ui/core';
import { convertFilter } from '@maplibre/maplibre-gl-style-spec';

import { PoiService } from '../../data-access/poi.service';
import { BASEMAPS, DEFAULT_BASEMAP, type BasemapId } from '../../config/basemaps';
import { COLOMBIA_LABEL_AREA } from '../../config/colombia-label-area';
import {
  COLOMBIA_MAINLAND_BOUNDS,
  COLOMBIA_MAX_BOUNDS,
  ISLANDS_MAX_BOUNDS,
  ISLANDS_VIEW_BOUNDS,
  ISLANDS_CENTER,
  TRANSITION_BOUNDS,
  islandsMinimumZoom,
} from '../../config/map-config';
import type { FeatureCollection, MultiPolygon } from 'geojson';
import type { Bbox } from '../../data-access/poi.types';
import { PoiSelection } from '../../models/poi-selection';
import { FeatureCategory } from '../../../../shared/poi/feature-category';
import { Accessibility } from '../../../../core/accessibility/accessibility.service';

@Component({
  selector: 'app-map-canvas',
  imports: [TuiLoader],
  templateUrl: './map-canvas.html',
  host: {
    class: 'block h-full w-full',
  },
})
export class MapCanvas {
  private readonly native = inject(PlatformService).native;
  private readonly destroyRef = inject(DestroyRef);
  private readonly zone = inject(NgZone);
  private readonly poiService = inject(PoiService);
  private readonly accessibility = inject(Accessibility);

  private readonly mapContainer = viewChild.required<ElementRef<HTMLElement>>('mapContainer');

  private map?: Map;
  private poiRequest?: Subscription;
  private poiData: FeatureCollection = { type: 'FeatureCollection', features: [] };
  private activeBasemap: BasemapId = DEFAULT_BASEMAP;
  private styleReady = false;
  protected readonly mapVisible = signal(false);
  protected readonly mapLoadFailed = signal(false);
  protected readonly poisRateLimited = signal(false);
  private maskTimeout?: ReturnType<typeof setTimeout>;
  private maskGeneration = 0;
  private changingBounds = false;
  private finishAreaTransition?: () => void;
  private mainlandCamera?: {
    center: [number, number];
    zoom: number;
    bearing: number;
    pitch: number;
  };
  readonly islandsActive = signal(false);
  private styleTimer?: ReturnType<typeof setTimeout>;
  private styleAbort?: AbortController;

  readonly basemap = input<BasemapId>(DEFAULT_BASEMAP);
  readonly basemapSettled = output<{ id: BasemapId; success: boolean }>();

  readonly highContrast = input(false);
  readonly categories = input<readonly FeatureCategory[]>([]);

  readonly poiSelected = output<PoiSelection>();

  constructor() {
    effect(() => {
      // Reactive dependency: Executes again after change
      this.categories();
      this.loadPois();
    });

    effect(() => {
      const requested = this.basemap();
      if (this.styleReady && requested !== this.activeBasemap) {
        void this.changeBasemap(requested);
      }
    });

    effect(() => {
      const highContrast = this.highContrast();
      if (this.map?.getLayer('neighboring-land')) {
        this.map.setPaintProperty(
          'neighboring-land',
          'fill-color',
          highContrast ? '#303437' : '#deded8',
        );
        this.map.setPaintProperty(
          'colombia-border',
          'line-color',
          highContrast ? '#ffffff' : '#60746e',
        );
      }
    });

    afterNextRender({
      write: () => {
        setWorkerUrl('/maplibre/maplibre-gl-worker.mjs');

        this.zone.runOutsideAngular(() => {
          this.initializeMap();
        });
      },
    });

    this.destroyRef.onDestroy(() => {
      if (this.finishAreaTransition) this.map?.off('moveend', this.finishAreaTransition);
      this.styleAbort?.abort();
      clearTimeout(this.styleTimer);
      clearTimeout(this.maskTimeout);
      this.poiRequest?.unsubscribe();
      this.map?.remove();
    });
  }

  private getPoiSelectionFromProperties(properties: Record<string, unknown>): PoiSelection {
    return {
      id: typeof properties['poiId'] === 'string' ? properties['poiId'] : '',
      name: typeof properties['name'] === 'string' ? properties['name'] : null,
      category: String(properties['category'] ?? ''),
    };
  }

  private initializeMap(): void {
    this.map = new Map({
      container: this.mapContainer().nativeElement,
      style: BASEMAPS.find((style) => style.id === DEFAULT_BASEMAP)!.url,
      bounds: COLOMBIA_MAINLAND_BOUNDS,
      fitBoundsOptions: { padding: 32 },
      maxBounds: COLOMBIA_MAX_BOUNDS,
      renderWorldCopies: false,
      ...(this.native && { attributionControl: { compact: true } }),
    });

    this.map.on('sourcedata', (event) => {
      if (event.sourceId === 'country-boundaries' && event.isSourceLoaded)
        this.revealWhenMaskRendered();
    });
    this.startMaskLoading();

    this.map.on('load', () => {
      // MapLibre initially expands compact credits. Toggle once, preserving user changes.
      if (this.native) {
        this.mapContainer().nativeElement
          .querySelector<HTMLElement>('.maplibregl-compact-show .maplibregl-ctrl-attrib-button')
          ?.click();
      }
      this.styleReady = true;
      this.initializeGeographicLayers();
      this.initializePoiLayer();
      this.loadPois();
      if (this.basemap() !== this.activeBasemap) void this.changeBasemap(this.basemap());

      this.map?.on('click', 'poi-points', (event) => {
        const properties = event.features?.[0]?.properties;

        if (!properties || typeof properties['poiId'] !== 'string') {
          return;
        }

        const selection = this.getPoiSelectionFromProperties(properties);

        if (this.native && this.map) {
          const { clientWidth, clientHeight } = this.map.getContainer();
          const landscape = window.matchMedia('(orientation: landscape)').matches;
          this.map.easeTo({
            center: event.lngLat,
            offset: landscape ? [-clientWidth * 0.25, 22] : [0, -clientHeight * 0.18],
            duration: 220,
          });
        }
        this.zone.run(() => {
          this.poiSelected.emit(selection);
        });
      });
    });

    this.map.on('moveend', () => {
      if (!this.changingBounds && !this.finishAreaTransition) this.loadPois();
    });
  }

  private async changeBasemap(id: BasemapId): Promise<void> {
    const map = this.map;
    if (!map) return;
    const previous = this.activeBasemap;
    const previousStyle = map.getStyle();
    let styleApplied = false;
    const controller = new AbortController();
    this.styleAbort = controller;

    try {
      // Fetch first so a failed style request cannot replace the working style.
      const response = await fetch(BASEMAPS.find((style) => style.id === id)!.url, {
        signal: controller.signal,
      });
      if (!response.ok) throw new Error(`Style request failed: ${response.status}`);
      const style = (await response.json()) as StyleSpecification;
      if (controller.signal.aborted) return;
      await new Promise<void>((resolve, reject) => {
        const loaded = (): void => {
          clearTimeout(this.styleTimer);
          map.off('style.load', loaded);
          resolve();
        };
        map.on('style.load', loaded);
        this.styleTimer = setTimeout(() => {
          map.off('style.load', loaded);
          reject(new Error('Style loading timed out'));
        }, 15000);
        try {
          this.startMaskLoading();
          styleApplied = true;
          map.setStyle(style);
        } catch (error) {
          clearTimeout(this.styleTimer);
          map.off('style.load', loaded);
          reject(error);
        }
      });
      if (controller.signal.aborted) return;
      this.initializeGeographicLayers();
      this.initializePoiLayer();
      this.activeBasemap = id;
      this.zone.run(() => this.basemapSettled.emit({ id, success: true }));
    } catch (error) {
      if (controller.signal.aborted) return;
      console.error('Failed to change basemap:', error);
      // The snapshot includes the custom source and layer as well as the previous basemap.
      if (styleApplied) {
        this.startMaskLoading();
        map.once('style.load', () => {
          this.initializeGeographicLayers();
          this.initializePoiLayer();
        });
        map.setStyle(previousStyle);
      }
      this.zone.run(() => this.basemapSettled.emit({ id: previous, success: false }));
    }
  }
  toggleExplorationArea(): void {
    const map = this.map;
    if (!map) return;

    const showIslands = !this.islandsActive();
    if (showIslands) {
      const center = map.getCenter();
      this.mainlandCamera = {
        center: [center.lng, center.lat],
        zoom: map.getZoom(),
        bearing: map.getBearing(),
        pitch: map.getPitch(),
      };
    }

    // Temporarily allow travel between the two areas; apply the destination bounds
    // after the camera arrives so setMaxBounds does not snap it across the map.
    this.changingBounds = true;
    if (this.finishAreaTransition) map.off('moveend', this.finishAreaTransition);
    map.stop();
    map.setMaxBounds(TRANSITION_BOUNDS);
    this.changingBounds = false;
    this.islandsActive.set(showIslands);

    const animate = !this.accessibility.preferences().reducedMotion;
    const targetBounds = showIslands ? ISLANDS_MAX_BOUNDS : COLOMBIA_MAX_BOUNDS;
    const islandCamera = showIslands
      ? map.cameraForBounds(ISLANDS_VIEW_BOUNDS, { padding: 24, bearing: 0, pitch: 0 })
      : undefined;
    const container = map.getContainer();
    const target = showIslands
      ? islandCamera && {
          ...islandCamera,
          center: ISLANDS_CENTER,
          zoom: Math.max(
            islandCamera.zoom ?? 0,
            islandsMinimumZoom(container.clientWidth, container.clientHeight),
          ),
        }
      : this.mainlandCamera;
    const finish = (): void => {
      map.off('moveend', finish);
      if (this.finishAreaTransition !== finish) return;
      this.finishAreaTransition = undefined;
      this.changingBounds = true;
      map.setMaxBounds(targetBounds);
      this.changingBounds = false;
      this.loadPois();
    };
    this.finishAreaTransition = finish;
    if (target) {
      if (animate) {
        map.once('moveend', finish);
        map.flyTo(target);
        if (!map.isMoving()) finish();
      } else {
        map.jumpTo(target);
        finish();
      }
    } else {
      finish();
    }
  }

  private startMaskLoading(): void {
    const generation = ++this.maskGeneration;
    clearTimeout(this.maskTimeout);
    this.zone.run(() => {
      this.mapVisible.set(false);
      this.mapLoadFailed.set(false);
    });
    this.maskTimeout = setTimeout(() => {
      if (generation === this.maskGeneration) this.zone.run(() => this.mapLoadFailed.set(true));
    }, 30000);
  }

  private revealWhenMaskRendered(): void {
    const map = this.map;
    if (!map || !this.styleReady || !map.getLayer('neighboring-land')) return;
    const generation = this.maskGeneration;
    map.once('render', () => {
      if (generation !== this.maskGeneration) return;
      clearTimeout(this.maskTimeout);
      this.zone.run(() => {
        this.mapLoadFailed.set(false);
        this.mapVisible.set(true);
      });
    });
    map.triggerRepaint();
  }

  private filterPlaceLabels(): void {
    const map = this.map;
    if (!map) return;
    for (const layer of map.getStyle().layers) {
      if (layer.type !== 'symbol' || layer['source-layer'] !== 'place') continue;
      const area: ['within', MultiPolygon] = ['within', COLOMBIA_LABEL_AREA];
      map.setFilter(
        layer.id,
        layer.filter !== undefined ? ['all', convertFilter(layer.filter), area] : area,
      );
    }
  }

  private initializeGeographicLayers(): void {
    const map = this.map;
    if (!map) return;
    this.filterPlaceLabels();
    if (!map.getSource('country-boundaries')) {
      map.addSource('country-boundaries', {
        type: 'geojson',
        data: '/map/colombia-region.geojson',
        attribution:
          'Land and boundaries: <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      });
    }
    if (!map.getLayer('neighboring-land')) {
      map.addLayer({
        id: 'neighboring-land',
        type: 'fill',
        source: 'country-boundaries',
        filter: ['==', ['get', 'colombia'], false],
        paint: { 'fill-color': this.highContrast() ? '#303437' : '#deded8', 'fill-opacity': 1 },
      });
    }
    if (!map.getLayer('colombia-border')) {
      map.addLayer({
        id: 'colombia-border',
        type: 'line',
        source: 'country-boundaries',
        filter: ['==', ['get', 'colombia'], true],
        paint: { 'line-color': this.highContrast() ? '#ffffff' : '#60746e', 'line-width': 1 },
      });
    }
    if (map.getLayer('poi-points')) map.moveLayer('poi-points');
    if (map.isSourceLoaded('country-boundaries')) this.revealWhenMaskRendered();
  }

  private initializePoiLayer(): void {
    if (!this.map) return;

    if (!this.map.getSource('pois'))
      this.map.addSource('pois', {
        type: 'geojson',
        data: this.poiData,
      });

    if (!this.map.getLayer('poi-points'))
      this.map.addLayer({
        id: 'poi-points',
        type: 'circle',
        source: 'pois',
        paint: {
          'circle-radius': 6,
          'circle-color': '#167c80',
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 1.5,
        },
      });
  }

  protected loadPois(): void {
    if (!this.map || !this.styleReady) return;

    const bounds = this.map.getBounds();

    const bbox: Bbox = [bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()];

    this.poiRequest?.unsubscribe();

    this.poiRequest = this.poiService.getWithin(bbox, [...this.categories()]).subscribe({
      next: (collection) => {
        this.poisRateLimited.set(false);
        const mapCollection = {
          ...collection,
          features: collection.features.map((feature) => ({
            ...feature,
            properties: {
              ...feature.properties,
              poiId: feature.id,
            },
          })),
        };

        this.poiData = mapCollection;
        const source = this.map?.getSource('pois');

        if (source instanceof GeoJSONSource) {
          void source.setData(mapCollection).catch((error: unknown) => {
            console.error('Failed to update POI layer:', error);
          });
        }
      },
      error: (error: unknown) => {
        if (error instanceof HttpErrorResponse && error.status === 429) {
          this.poisRateLimited.set(true);
          return;
        }
        console.error('Failed to fetch POIs:', error);
      },
    });
  }
}
