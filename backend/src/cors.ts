import type { INestApplication } from '@nestjs/common';

export function configureCors(
  app: INestApplication,
  allowedOrigins: string | undefined,
): void {
  const origins = (allowedOrigins ?? '')
    .split(',')
    .map((origin) => origin.trim())
    .filter((origin) => origin && origin !== '*' && origin !== 'null');

  if (!origins.length) return;

  app.enableCors({
    origin: origins,
    methods: ['GET', 'HEAD', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'Accept'],
    credentials: false,
  });
}
