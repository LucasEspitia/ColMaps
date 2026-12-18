import 'reflect-metadata';

import { Test, type TestingModule } from '@nestjs/testing';
import type { INestApplication } from '@nestjs/common';
import { EntityManager } from '@mikro-orm/postgresql';
import request from 'supertest';
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';

import { configureCors } from '../src/cors';
import { AppController } from '../src/app.controller';

describe('AppController (HTTP)', () => {
  let app: INestApplication;

  const execute = vi.fn().mockResolvedValue([{ postgis_version: '3.6.0' }]);

  beforeAll(async () => {
    const moduleFixture: TestingModule = await Test.createTestingModule({
      controllers: [AppController],
      providers: [
        {
          provide: EntityManager,
          useValue: {
            getConnection: () => ({ execute }),
          },
        },
      ],
    }).compile();

    app = moduleFixture.createNestApplication();
    configureCors(app, 'https://localhost, capacitor://localhost, , *, null');
    await app.init();
  });

  afterAll(async () => {
    await app?.close();
  });

  it.each(['https://localhost', 'capacitor://localhost'])(
    'allows the exact Capacitor origin %s without credentials',
    async (origin) => {
      const server = request(app.getHttpServer() as import('node:http').Server);
      const response = await server
        .get('/health')
        .set('Origin', origin)
        .expect(200)
        .expect('Access-Control-Allow-Origin', origin)
        .expect('Vary', /Origin/);
      expect(
        response.headers['access-control-allow-credentials'],
      ).toBeUndefined();

      await server
        .options('/health')
        .set('Origin', origin)
        .set('Access-Control-Request-Method', 'GET')
        .set('Access-Control-Request-Headers', 'content-type')
        .expect(204)
        .expect('Access-Control-Allow-Origin', origin)
        .expect('Access-Control-Allow-Methods', 'GET,HEAD,OPTIONS')
        .expect('Access-Control-Allow-Headers', 'Content-Type,Accept');
    },
  );

  it.each(['https://localhost.example.org', 'http://localhost', 'null'])(
    'does not grant cross-origin access to %s',
    async (origin) => {
      const response = await request(
        app.getHttpServer() as import('node:http').Server,
      )
        .get('/health')
        .set('Origin', origin)
        .expect(200);
      expect(response.headers['access-control-allow-origin']).toBeUndefined();
    },
  );

  it('GET /health returns the database status', async () => {
    const response = await request(
      app.getHttpServer() as import('node:http').Server,
    )
      .get('/health')
      .expect(200);

    expect(response.body).toEqual({
      status: 'ok',
      database: 'connected',
      postgis: '3.6.0',
    });

    expect(execute).toHaveBeenCalledWith(
      'SELECT PostGIS_Version() AS postgis_version',
    );
  });
});
