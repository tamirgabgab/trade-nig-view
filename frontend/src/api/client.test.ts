import { stubFetchJson } from '../test/render.tsx';
import { ApiError, apiGet } from './client.ts';
import { parseHealth } from './health.ts';

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('apiGet', () => {
  it('parses a successful response', async () => {
    stubFetchJson(200, { status: 'ok', version: '1.2.3', offline: false, providers: [] });

    await expect(apiGet('/health', parseHealth)).resolves.toEqual({
      attention: 0,
      status: 'ok',
      version: '1.2.3',
      offline: false,
    });
  });

  it('turns problem+json into an ApiError', async () => {
    stubFetchJson(404, {
      type: 'about:blank',
      title: 'Not Found',
      status: 404,
      detail: 'Unknown symbol XYZ',
      code: 'symbol_not_found',
    });

    const error: unknown = await apiGet('/bars', parseHealth).catch((err: unknown) => err);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 404,
      code: 'symbol_not_found',
      message: 'Unknown symbol XYZ',
    });
  });

  it('says why a body is refused in the backend’s own words, not a library’s', async () => {
    const refused = (msg: string) => ({
      title: 'Unprocessable Content',
      status: 422,
      detail: 'Request validation failed',
      code: 'validation_error',
      errors: [{ loc: ['body'], msg, type: 'value_error' }],
    });
    stubFetchJson(422, refused('Value error, Hold: nothing goes to it'));
    await expect(apiGet('/bars', parseHealth)).rejects.toThrow('Hold: nothing goes to it');
    stubFetchJson(422, refused('Input should be a valid integer'));
    await expect(apiGet('/bars', parseHealth)).rejects.toThrow('Request validation failed');
  });

  it('rejects a body that does not match the expected shape', async () => {
    stubFetchJson(200, { status: 'ok' });

    await expect(apiGet('/health', parseHealth)).rejects.toThrow('Unexpected /api/health response');
  });
});
