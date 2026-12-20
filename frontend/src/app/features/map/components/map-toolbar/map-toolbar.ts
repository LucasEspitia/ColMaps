import { NgTemplateOutlet } from '@angular/common';
import {
  afterNextRender,
  inject,
  Injector,
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';

import { FormsModule } from '@angular/forms';

import { TuiActiveZone } from '@taiga-ui/cdk';
import { TuiButton, TuiIcon, TuiScrollbar, TuiTextfield } from '@taiga-ui/core';
import { TuiChip, TuiChevron, TuiDataListWrapper, TuiSelect } from '@taiga-ui/kit';

import { BASEMAPS, DEFAULT_BASEMAP, type BasemapId } from '../../config/basemaps';

import { CATEGORY_OPTIONS } from '../../../../shared/poi/category-options';
import type { FeatureCategory } from '../../../../shared/poi/feature-category';

@Component({
  selector: 'app-map-toolbar',
  imports: [
    NgTemplateOutlet,
    FormsModule,
    TuiButton,
    TuiIcon,
    TuiChip,
    TuiActiveZone,
    TuiScrollbar,
    TuiTextfield,
    TuiChevron,
    TuiDataListWrapper,
    TuiSelect,
  ],
  templateUrl: './map-toolbar.html',
  styleUrl: './map-toolbar.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    class: 'block',
    '(keydown.escape)': 'onEscape($event)',
  },
})
export class MapToolbar {
  readonly native = input(false);
  readonly settings = output<void>();
  readonly compact = input(false);
  readonly previewOpen = input(false);
  readonly panelOpened = output<void>();
  protected readonly panel = signal<'categories' | 'styles'>('categories');
  private readonly injector = inject(Injector);
  private readonly sheet = viewChild<ElementRef<HTMLDialogElement>>('sheet');

  protected showPanel(panel: 'categories' | 'styles'): void {
    this.panel.set(panel);
    this.panelOpened.emit();
    // Render the requested controls before the dialog assigns initial focus.
    afterNextRender(() => this.sheet()?.nativeElement.showModal(), { injector: this.injector });
  }

  protected startY = 0;
  protected onDrag(event: TouchEvent): void {
    if (event.changedTouches[0].clientY - this.startY > 32) this.dismissPanel();
  }

  protected dismissPanel(): void {
    this.sheet()?.nativeElement.close();
  }

  readonly highContrast = input(false);
  readonly basemap = input<BasemapId>(DEFAULT_BASEMAP);
  readonly basemapLoading = input(false);
  readonly basemapError = input(false);
  readonly basemapChanged = output<BasemapId>();
  readonly islandsActive = input(false);
  readonly explorationAreaChanged = output<void>();
  protected readonly basemaps = computed(() =>
    BASEMAPS.filter((style) => (style.id === 'dark') === this.highContrast()).map(
      (style) => style.id,
    ),
  );
  protected readonly stringifyBasemap = (id: BasemapId): string =>
    BASEMAPS.find((style) => style.id === id)?.label ?? '';

  protected selectBasemap(id: BasemapId | null): void {
    if (id && this.basemaps().includes(id) && id !== this.basemap()) this.basemapChanged.emit(id);
  }
  readonly selectedCategories = input.required<readonly FeatureCategory[]>();
  readonly categoriesChanged = output<FeatureCategory[]>();

  protected readonly categories = CATEGORY_OPTIONS;

  protected isSelected(category: FeatureCategory): boolean {
    return this.selectedCategories().includes(category);
  }

  protected toggleCategory(category: FeatureCategory): void {
    const current = this.selectedCategories();

    const next = current.includes(category)
      ? current.filter((item) => item !== category)
      : [...current, category];

    this.categoriesChanged.emit(next);
  }

  protected clearFilters(): void {
    this.categoriesChanged.emit([]);
  }

  // Disclosure panel and keyboard navigation.
  protected readonly open = signal(false);
  private readonly categoriesTrigger =
    viewChild<ElementRef<HTMLButtonElement>>('categoriesTrigger');

  protected toggleDropdown(): void {
    this.open.update((open) => !open);
  }

  protected showAllCategories(): void {
    this.categoriesTrigger()?.nativeElement.focus({ preventScroll: true });
    this.open.set(true);
  }

  protected closeDropdown(): void {
    if (this.compact()) {
      this.dismissPanel();
      return;
    }
    this.open.set(false);
    this.categoriesTrigger()?.nativeElement.focus({ preventScroll: true });
  }

  protected onEscape(event: Event): void {
    if (!this.open()) return;

    event.preventDefault();
    event.stopPropagation();

    this.closeDropdown();
  }

  protected onActiveZoneChange(active: boolean): void {
    if (!active) {
      this.open.set(false);
    }
  }

  // Active filter chips and overflow.
  protected readonly activeCategories = computed(() =>
    this.categories.filter((category) => this.selectedCategories().includes(category.id)),
  );

  protected readonly visibleCategories = computed(() => this.activeCategories().slice(0, 3));

  protected readonly hiddenCategoryCount = computed(
    () => this.activeCategories().length - this.visibleCategories().length,
  );

  protected removeCategory(category: FeatureCategory): void {
    // Move focus before the parent removes this chip from the DOM.
    this.categoriesTrigger()?.nativeElement.focus({ preventScroll: true });
    this.categoriesChanged.emit(this.selectedCategories().filter((item) => item !== category));
  }
}
