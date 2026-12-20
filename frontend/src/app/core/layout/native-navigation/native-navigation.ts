import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { TuiIcon } from '@taiga-ui/core';
import { NAVIGATION } from '../navigation';

@Component({
  selector: 'app-native-navigation',
  imports: [RouterLink, RouterLinkActive, TuiIcon],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <nav aria-label="Main navigation">
      @for (item of items; track item.route) {
        <a [routerLink]="item.route" routerLinkActive="active" ariaCurrentWhenActive="page"
           [routerLinkActiveOptions]="{ exact: item.route === '/' }">
          <tui-icon [icon]="item.icon" aria-hidden="true" />
          {{ item.route === '/map' ? 'Map' : item.label }}
        </a>
      }
    </nav>
  `,
  styleUrl: './native-navigation.css',
})
export class NativeNavigation {
  protected readonly items = NAVIGATION;
}
