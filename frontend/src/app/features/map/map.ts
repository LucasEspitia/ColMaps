import { PlatformService } from '../../core/platform/platform.service';
import { BreakpointObserver } from '@angular/cdk/layout';
import { Component, inject, signal, computed, effect, untracked } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { ActivatedRoute, Router } from '@angular/router';

import { MapCanvas } from './components/map-canvas/map-canvas';
import { PoiPreview } from './components/poi-preview/poi-preview';
import { MapToolbar } from './components/map-toolbar/map-toolbar';

import { parseCategoryQuery } from '../../shared/poi/category-query';
import type { FeatureCategory } from '../../shared/poi/feature-category';
import type { PoiDetailState } from './models/poi-detail-state';
import { PoiSelection } from './models/poi-selection';

import { PoiService } from './data-access/poi.service';
import { DEFAULT_BASEMAP, type BasemapId } from './config/basemaps';
import { Accessibility } from '../../core/accessibility/accessibility.service';

@Component({
  selector: 'app-map',
  imports: [MapCanvas, PoiPreview, MapToolbar],
  templateUrl: './map.html',
  host: {
    '(window:colmapsback)': 'onBack($event)',
    class: 'block h-full min-h-0 w-full',
  },
})
export class MapComponent {
  protected readonly native = inject(PlatformService).native;
  protected readonly compact = this.native ? () => true : toSignal(
    inject(BreakpointObserver)
      .observe('(width < 768px), (width < 1024px) and (height <= 600px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  private readonly poiService = inject(PoiService);
  protected readonly accessibility = inject(Accessibility);
  private normalBasemap: BasemapId = DEFAULT_BASEMAP;
  protected readonly highContrast = computed(() => this.accessibility.preferences().highContrast);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  protected readonly basemap = signal<BasemapId>(DEFAULT_BASEMAP);
  protected readonly basemapLoading = signal(false);
  protected readonly basemapError = signal(false);

  protected readonly selectedPoi = signal<PoiSelection | null>(null);

  readonly selectedCategories = computed(() =>
    parseCategoryQuery(this.queryParamMap().get('categories')),
  );

  protected readonly poiDetailState = toSignal(
    toObservable(this.selectedPoi).pipe(
      switchMap((poi) => {
        if (!poi) {
          return of<PoiDetailState>({ status: 'idle' });
        }

        return this.poiService.getById(poi.id).pipe(
          map((data): PoiDetailState => ({
            status: 'success',
            data,
          })),
          startWith<PoiDetailState>({ status: 'loading' }),
          catchError(() => of<PoiDetailState>({ status: 'error' })),
        );
      }),
    ),
    { initialValue: { status: 'idle' } as PoiDetailState },
  );

  private readonly queryParamMap = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot.queryParamMap,
  });

  constructor() {
    effect(() => {
      const highContrast = this.highContrast();
      untracked(() => this.requestBasemap(highContrast ? 'dark' : this.normalBasemap));
    });
  }

  private requestBasemap(id: BasemapId): void {
    if (id !== this.basemap() && !this.basemapLoading()) {
      this.basemapError.set(false);
      this.basemapLoading.set(true);
      this.basemap.set(id);
    }
  }

  protected onBasemapChanged(id: BasemapId): void {
    if (this.highContrast() || id === 'dark' || this.basemapLoading()) return;
    this.normalBasemap = id;
    this.requestBasemap(id);
  }

  protected onBasemapSettled(result: { id: BasemapId; success: boolean }): void {
    const requested = this.basemap();
    this.basemap.set(result.id);
    this.basemapError.set(!result.success);
    this.basemapLoading.set(false);
    const desired = this.highContrast() ? 'dark' : this.normalBasemap;
    // Apply a preference changed during loading, without repeatedly retrying failures.
    if (desired !== requested) this.requestBasemap(desired);
  }

  protected onBack(event: Event): void {
    if (event.defaultPrevented || !this.native || this.accessibility.panelOpen()) return;
    const dialog = document.querySelector<HTMLDialogElement>('dialog.map-sheet[open]');
    if (dialog) dialog.close();
    else if (this.selectedPoi()) this.closePoiPreview();
    else return;
    event.preventDefault();
  }

  protected onPoiSelected(poi: PoiSelection): void {
    this.selectedPoi.set(poi);
  }

  protected closePoiPreview(): void {
    this.selectedPoi.set(null);
  }

  protected onCategoriesChanged(categories: FeatureCategory[]): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        categories: categories.length ? categories.join(',') : null,
      },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }
}

