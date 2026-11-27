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
} from '@angular/core';

import { GeoJSONSource, Map, setWorkerUrl, type StyleSpecification } from 'maplibre-gl';
import { Subscription } from 'rxjs';

import { PoiService } from '../../data-access/poi.service';
import { BASEMAPS, DEFAULT_BASEMAP, type BasemapId } from '../../basemaps';
import { COLOMBIA_MAX_BOUNDS } from '../../map-config';
import type { FeatureCollection } from 'geojson';
import type { Bbox } from '../../data-access/poi.types';
import { PoiSelection } from '../../models/poi-selection';
import { FeatureCategory } from '../../../../shared/poi/feature-category';

@Component({
  selector: 'app-map-canvas',
  templateUrl: './map-canvas.html',
  host: {
    class: 'block h-full w-full',
  },
})
export class MapCanvas {
  private readonly destroyRef = inject(DestroyRef);
  private readonly zone = inject(NgZone);
  private readonly poiService = inject(PoiService);

  private readonly mapContainer = viewChild.required<ElementRef<HTMLElement>>('mapContainer');

  private map?: Map;
  private poiRequest?: Subscription;
  private poiData: FeatureCollection = { type: 'FeatureCollection', features: [] };
  private activeBasemap: BasemapId = DEFAULT_BASEMAP;
  private styleReady = false;
  private styleTimer?: ReturnType<typeof setTimeout>;
  private styleAbort?: AbortController;

  readonly basemap = input<BasemapId>(DEFAULT_BASEMAP);
  readonly basemapSettled = output<{ id: BasemapId; success: boolean }>();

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

    afterNextRender({
      write: () => {
        setWorkerUrl('/maplibre/maplibre-gl-worker.mjs');

        this.zone.runOutsideAngular(() => {
          this.initializeMap();
        });
      },
    });

    this.destroyRef.onDestroy(() => {
      this.styleAbort?.abort();
      clearTimeout(this.styleTimer);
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
      center: [-74.0721, 4.711],
      zoom: 4,
      maxBounds: COLOMBIA_MAX_BOUNDS,
      renderWorldCopies: false,
    });

    this.map.on('load', () => {
      this.styleReady = true;
      this.initializePoiLayer();
      this.loadPois();
      if (this.basemap() !== this.activeBasemap) void this.changeBasemap(this.basemap());

      this.map?.on('click', 'poi-points', (event) => {
        const properties = event.features?.[0]?.properties;

        if (!properties || typeof properties['poiId'] !== 'string') {
          return;
        }

        const selection = this.getPoiSelectionFromProperties(properties);

        this.zone.run(() => {
          this.poiSelected.emit(selection);
        });
      });
    });

    this.map.on('moveend', () => {
      this.loadPois();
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
          styleApplied = true;
          map.setStyle(style);
        } catch (error) {
          clearTimeout(this.styleTimer);
          map.off('style.load', loaded);
          reject(error);
        }
      });
      if (controller.signal.aborted) return;
      this.initializePoiLayer();
      this.activeBasemap = id;
      this.zone.run(() => this.basemapSettled.emit({ id, success: true }));
    } catch (error) {
      if (controller.signal.aborted) return;
      console.error('Failed to change basemap:', error);
      // The snapshot includes the custom source and layer as well as the previous basemap.
      if (styleApplied) {
        map.once('style.load', () => this.initializePoiLayer());
        map.setStyle(previousStyle);
      }
      this.zone.run(() => this.basemapSettled.emit({ id: previous, success: false }));
    }
  }
  private initializePoiLayer(): void {
    if (!this.map) return;

    if (!this.map.getSource('pois')) this.map.addSource('pois', {
      type: 'geojson',
      data: this.poiData,
    });

    if (!this.map.getLayer('poi-points')) this.map.addLayer({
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

  private loadPois(): void {
    if (!this.map || !this.styleReady) return;

    const bounds = this.map.getBounds();

    const bbox: Bbox = [bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()];

    this.poiRequest?.unsubscribe();

    this.poiRequest = this.poiService.getWithin(bbox, [...this.categories()]).subscribe({
      next: (collection) => {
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
        console.error('Failed to fetch POIs:', error);
      },
    });
  }
}






