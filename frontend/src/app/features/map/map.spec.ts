import { Component, input, output, signal } from '@angular/core';
import { Subject } from 'rxjs';
import { PoiService } from './data-access/poi.service';
import type { PoiDetail } from './data-access/poi.types';
import type { PoiDetailState } from './models/poi-detail-state';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { MapCanvas } from './components/map-canvas/map-canvas';
import { PoiPreview } from './components/poi-preview/poi-preview';
import { MapComponent } from './map';
import { MapToolbar } from './components/map-toolbar/map-toolbar';
import type { FeatureCategory } from '../../shared/poi/feature-category';
import { Accessibility } from '../../core/accessibility/accessibility.service';
import { DEFAULT_BASEMAP, type BasemapId } from './config/basemaps';
import type { PoiSelection } from './models/poi-selection';

@Component({ selector: 'app-map-canvas', template: '' })
class MapCanvasStub {
  readonly highContrast = input(false);
  readonly islandsActive = signal(false);
  toggleExplorationArea = vi.fn();
  readonly basemap = input<BasemapId>(DEFAULT_BASEMAP);
  readonly basemapSettled = output<{ id: BasemapId; success: boolean }>();
  readonly categories = input<readonly FeatureCategory[]>([]);
  readonly poiSelected = output<PoiSelection>();
}

@Component({ selector: 'app-map-toolbar', template: '' })
class MapToolbarStub {
  readonly settings = output<void>();
  readonly native = input(false);
  readonly compact = input(false);
  readonly previewOpen = input(false);
  readonly panelOpened = output<void>();
  readonly islandsActive = input(false);
  readonly explorationAreaChanged = output<void>();
  readonly highContrast = input(false);
  readonly basemap = input<BasemapId>(DEFAULT_BASEMAP);
  readonly basemapLoading = input(false);
  readonly basemapError = input(false);
  readonly basemapChanged = output<BasemapId>();
  readonly selectedCategories = input.required<readonly FeatureCategory[]>();
  readonly categoriesChanged = output<FeatureCategory[]>();
}

@Component({ selector: 'app-poi-preview', template: '' })
class PoiPreviewStub {
  readonly native = input(false);
  readonly compact = input(false);
  readonly poi = input.required<PoiSelection>();
  readonly detailState = input.required<PoiDetailState>();
  readonly closed = output<void>();
}

describe('MapComponent', () => {
  const getById = vi.fn<PoiService['getById']>();
  const preferences = signal({ highContrast: false });

  beforeEach(() => {
    preferences.set({ highContrast: false });
    getById.mockReset();
    getById.mockReturnValue(new Subject<PoiDetail>());
    TestBed.configureTestingModule({
      imports: [MapComponent],
      providers: [
        { provide: Accessibility, useValue: { preferences } },
        provideRouter([{ path: 'map', component: MapComponent }]),
        { provide: PoiService, useValue: { getById } },
      ],
    });
    TestBed.overrideComponent(MapComponent, {
      remove: { imports: [MapCanvas, PoiPreview, MapToolbar] },
      add: { imports: [MapCanvasStub, PoiPreviewStub, MapToolbarStub] },
    });
  });

  it('routes the San Andr?s toolbar action to the existing map', () => {
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(MapToolbarStub)).componentInstance as MapToolbarStub;
    const canvas = fixture.debugElement.query(By.directive(MapCanvasStub)).componentInstance as MapCanvasStub;
    toolbar.explorationAreaChanged.emit();
    expect(canvas.toggleExplorationArea).toHaveBeenCalledOnce();
  });

  it('starts with dark when high contrast is already enabled and rejects dark otherwise', () => {
    preferences.set({ highContrast: true });
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(MapToolbarStub)).componentInstance as MapToolbarStub;
    const canvas = fixture.debugElement.query(By.directive(MapCanvasStub)).componentInstance as MapCanvasStub;
    expect(canvas.basemap()).toBe('dark');
    canvas.basemapSettled.emit({ id: 'dark', success: true });
    fixture.detectChanges();
    preferences.set({ highContrast: false });
    fixture.detectChanges();
    canvas.basemapSettled.emit({ id: 'liberty', success: true });
    fixture.detectChanges();
    toolbar.basemapChanged.emit('dark');
    fixture.detectChanges();
    expect(canvas.basemap()).toBe('liberty');
  });

  it('switches to dark in high contrast and restores the last normal basemap', () => {
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(MapToolbarStub)).componentInstance as MapToolbarStub;
    const canvas = fixture.debugElement.query(By.directive(MapCanvasStub)).componentInstance as MapCanvasStub;
    toolbar.basemapChanged.emit('bright');
    fixture.detectChanges();
    canvas.basemapSettled.emit({ id: 'bright', success: true });
    fixture.detectChanges();
    preferences.set({ highContrast: true });
    fixture.detectChanges();
    expect(toolbar.highContrast()).toBe(true);
    expect(canvas.basemap()).toBe('dark');
    canvas.basemapSettled.emit({ id: 'dark', success: true });
    fixture.detectChanges();
    toolbar.basemapChanged.emit('positron');
    fixture.detectChanges();
    expect(canvas.basemap()).toBe('dark');
    preferences.set({ highContrast: false });
    fixture.detectChanges();
    expect(canvas.basemap()).toBe('bright');
  });

  it('applies a contrast change made while a style is loading', () => {
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(MapToolbarStub)).componentInstance as MapToolbarStub;
    const canvas = fixture.debugElement.query(By.directive(MapCanvasStub)).componentInstance as MapCanvasStub;
    toolbar.basemapChanged.emit('bright');
    fixture.detectChanges();
    preferences.set({ highContrast: true });
    fixture.detectChanges();
    expect(canvas.basemap()).toBe('bright');
    canvas.basemapSettled.emit({ id: 'bright', success: true });
    fixture.detectChanges();
    expect(canvas.basemap()).toBe('dark');
    preferences.set({ highContrast: false });
    fixture.detectChanges();
    canvas.basemapSettled.emit({ id: 'dark', success: true });
    fixture.detectChanges();
    expect(canvas.basemap()).toBe('bright');
  });

  it('does not retry a failed high contrast style indefinitely', () => {
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(MapToolbarStub)).componentInstance as MapToolbarStub;
    const canvas = fixture.debugElement.query(By.directive(MapCanvasStub)).componentInstance as MapCanvasStub;
    preferences.set({ highContrast: true });
    fixture.detectChanges();
    canvas.basemapSettled.emit({ id: 'liberty', success: false });
    fixture.detectChanges();
    expect(toolbar.basemapError()).toBe(true);
    expect(toolbar.basemapLoading()).toBe(false);
    expect(canvas.basemap()).toBe('liberty');
  });

  it('should synchronize category selection and clearing between the toolbar and canvas', async () => {
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(MapToolbarStub))
      .componentInstance as MapToolbarStub;
    const canvas = fixture.debugElement.query(By.directive(MapCanvasStub))
      .componentInstance as MapCanvasStub;

    expect(toolbar.selectedCategories()).toEqual([]);
    expect(canvas.categories()).toEqual([]);

    const categories: FeatureCategory[] = ['museums_culture', 'nature'];
    toolbar.categoriesChanged.emit(categories);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(toolbar.selectedCategories()).toEqual(categories);
    expect(canvas.categories()).toEqual(categories);

    toolbar.categoriesChanged.emit([]);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(toolbar.selectedCategories()).toEqual([]);
    expect(canvas.categories()).toEqual([]);
    expect(getById).not.toHaveBeenCalled();
  });

  it('should read categories from the URL and update or clear the category parameter', async () => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/map?categories=nature,museums_culture', MapComponent);
    const toolbar = harness.routeDebugElement!.query(By.directive(MapToolbarStub))
      .componentInstance as MapToolbarStub;
    const canvas = harness.routeDebugElement!.query(By.directive(MapCanvasStub))
      .componentInstance as MapCanvasStub;
    const router = TestBed.inject(Router);

    expect(toolbar.selectedCategories()).toEqual(['nature', 'museums_culture']);
    expect(canvas.categories()).toEqual(['nature', 'museums_culture']);

    toolbar.categoriesChanged.emit(['viewpoints']);
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(router.parseUrl(router.url).queryParams).toEqual({
      categories: 'viewpoints',
    });
    expect(canvas.categories()).toEqual(['viewpoints']);

    toolbar.categoriesChanged.emit([]);
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(router.url).toBe('/map');
    expect(toolbar.selectedCategories()).toEqual([]);
    expect(canvas.categories()).toEqual([]);

    await harness.navigateByUrl('/map?categories=attractions', MapComponent);
    expect(canvas.categories()).toEqual(['attractions']);
    expect(toolbar.selectedCategories()).toEqual(['attractions']);
  });

  it('should show the selected POI preview and reset selection and state when closed', () => {
    const response = new Subject<PoiDetail>();
    getById.mockReturnValue(response);
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();

    const canvases = fixture.debugElement.queryAll(By.directive(MapCanvasStub));
    expect(canvases).toHaveLength(1);
    expect(fixture.debugElement.query(By.directive(PoiPreviewStub))).toBeNull();

    const selection: PoiSelection = { id: 'N/123', name: 'Museo', category: 'museums_culture' };
    const canvas = canvases[0].componentInstance as MapCanvasStub;
    canvas.poiSelected.emit(selection);

    fixture.detectChanges();
    const preview = fixture.debugElement.query(By.directive(PoiPreviewStub))
      .componentInstance as PoiPreviewStub;
    expect(preview.poi()).toEqual(selection);
    expect(preview.detailState()).toEqual({ status: 'loading' });

    preview.closed.emit();
    fixture.detectChanges();
    expect(fixture.debugElement.query(By.directive(PoiPreviewStub))).toBeNull();
    expect(fixture.componentInstance['selectedPoi']()).toBeNull();
    expect(fixture.componentInstance['poiDetailState']()).toEqual({ status: 'idle' });
    expect(response.observed).toBe(false);
  });

  it('should ignore the previous response after selecting a different POI', () => {
    const first = new Subject<PoiDetail>();
    const second = new Subject<PoiDetail>();
    getById.mockReturnValueOnce(first).mockReturnValueOnce(second);
    const fixture = TestBed.createComponent(MapComponent);
    fixture.detectChanges();
    const canvas = fixture.debugElement.query(By.directive(MapCanvasStub))
      .componentInstance as MapCanvasStub;
    const selection: PoiSelection = { id: 'N/1', name: 'First', category: 'museums_culture' };
    canvas.poiSelected.emit(selection);
    fixture.detectChanges();
    canvas.poiSelected.emit({ ...selection, id: 'N/2', name: 'Second' });
    fixture.detectChanges();

    expect(getById.mock.calls).toEqual([['N/1'], ['N/2']]);
    expect(first.observed).toBe(false);
    const detail: PoiDetail = {
      id: 'N/1',
      name: 'First',
      category: 'museums_culture',
      categories: ['museums_culture'],
      subcategory: 'museum',
      coordinates: [-74, 4],
    };
    first.next(detail);
    fixture.detectChanges();
    const preview = fixture.debugElement.query(By.directive(PoiPreviewStub))
      .componentInstance as PoiPreviewStub;
    expect(preview.poi().id).toBe('N/2');
    expect(preview.detailState()).toEqual({ status: 'loading' });

    const latest = { ...detail, id: 'N/2', name: 'Second' };
    second.next(latest);
    fixture.detectChanges();
    expect(preview.detailState()).toEqual({ status: 'success', data: latest });
  });
});

