import { isPlatformBrowser } from '@angular/common';
import { inject, Injectable, PLATFORM_ID } from '@angular/core';
import { Capacitor } from '@capacitor/core';

@Injectable({ providedIn: 'root' })
export class PlatformService {
  readonly native = isPlatformBrowser(inject(PLATFORM_ID)) && Capacitor.isNativePlatform();
}
