// All requests use the TrainingHub origin; no external service is required.
export class ApiError extends Error {
  constructor(status) {
    super('Request failed');
    this.name = 'ApiError';
    this.status = status;
  }
}

const idKeys = new Set(['id', 'academia_id', 'perfil_id', 'usuario_id', 'instrutor_id',
  'aluno_id', 'plano_id', 'exercicio_id', 'treino_id', 'responsavel_instrutor_id',
  'userId', 'academiaId', 'perfilId', 'instrutorId', 'criado_por_usuario_id', 'decidido_por_usuario_id']);
// ID fields that the contracts allow to be null in responses (TH-58: treino_id and the
// decision author stay null while a recommendation is a draft).
const nullableIds = new Set(['instrutor_id', 'responsavel_instrutor_id', 'instrutorId', 'treino_id',
  'decidido_por_usuario_id']);
// Request fields that are arrays of strings (TH-57/58: grupos_alvo).
const stringArrays = new Set(['grupos_alvo']);

export function parseId(value) {
  if (typeof value !== 'string' || !/^[1-9][0-9]*$/.test(value)) return null;
  if (value.length > 19 || BigInt(value) > 9223372036854775807n) return null;
  return value;
}

export function parseCentavos(value) {
  if (typeof value !== 'string' || !/^(?:0|[1-9][0-9]*)$/.test(value)) return null;
  if (value.length > 19 || BigInt(value) > 9223372036854775807n) return null;
  return value;
}

export function parseDuracao(value) { return parseId(value); }

const exactFields = new Map([['valor_centavos', parseCentavos], ['duracao_dias', parseDuracao],
  ['valor_contratado_centavos', parseCentavos], ['duracao_contratada_dias', parseDuracao],
  ['series', parseId], ['repeticoes', parseId], ['ordem', parseId], ['descanso_segundos', parseCentavos]]);
// Exact fields that the contract also allows to be null (TH-45: descanso not defined).
const nullableExact = new Set(['descanso_segundos']);
// Fields that may be sent as null in request bodies (TH-44 PUT clears the responsible with null).
const nullableBody = new Set(['descanso_segundos', 'responsavel_instrutor_id']);

// Parse ID number tokens before Number can round them. Other primitives retain
// JSON.parse semantics. This is a grammar parser, not a text replacement pass.
// Plano price/duration tokens and the int64 Treino composition quantities
// (series, repeticoes, ordem, descanso_segundos) also retain their exact decimal.
export function parseJson(text) {
  let at = 0;
  const fail = () => { throw new SyntaxError('Invalid JSON response'); };
  const space = () => { while (at < text.length && /[\t\n\r ]/.test(text[at])) at++; };
  function string() {
    const start = at++;
    while (at < text.length) {
      const char = text[at++];
      if (char === '"') return JSON.parse(text.slice(start, at));
      if (char === '\\') at++;
    }
    return fail();
  }
  function value(key, depth = 0) {
    if (depth > 128) return fail();
    space();
    const char = text[at];
    if (exactFields.has(key)) {
      if (nullableExact.has(key) && text.slice(at, at + 4) === 'null') { at += 4; return null; }
      const match = /^(?:0|[1-9][0-9]*)/.exec(text.slice(at));
      if (!match || exactFields.get(key)(match[0]) === null) return fail();
      at += match[0].length;
      return match[0];
    }
    if (idKeys.has(key)) {
      if (nullableIds.has(key) && text.slice(at, at + 4) === 'null') { at += 4; return null; }
      const match = /^[1-9][0-9]*/.exec(text.slice(at));
      if (!match || parseId(match[0]) === null) return fail();
      at += match[0].length;
      return match[0];
    }
    if (char === '"') return string();
    if (char === '{' || char === '[') {
      at++;
      const object = char === '{';
      const result = object ? {} : [];
      const end = object ? '}' : ']';
      space();
      if (text[at] === end) { at++; return result; }
      while (at < text.length) {
        space();
        let member;
        if (object) {
          if (text[at] !== '"') return fail();
          member = string();
          space();
          if (text[at++] !== ':') return fail();
        }
        const parsed = value(member, depth + 1);
        if (object) Object.defineProperty(result, member, { value: parsed, enumerable: true, configurable: true, writable: true });
        else result.push(parsed);
        space();
        if (text[at] === end) { at++; return result; }
        if (text[at++] !== ',') return fail();
      }
      return fail();
    }
    const token = /^(?:true|false|null|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)/.exec(text.slice(at));
    if (!token) return fail();
    at += token[0].length;
    return JSON.parse(token[0]);
  }
  const result = value();
  space();
  if (at !== text.length) return fail();
  return result;
}

// Application DTOs are flat. Only validated ID strings may become raw JSON
// numbers; all other fields use the native string escaping and scalar encoding.
// The two exact Plano fields use the same validated raw-token path as IDs.
export function serializeBody(dto) {
  if (!dto || Object.getPrototypeOf(dto) !== Object.prototype) throw new ApiError(400);
  return '{' + Object.entries(dto).map(([key, value]) => {
    let encoded;
    if (nullableBody.has(key) && value === null) {
      encoded = 'null';
    } else if (stringArrays.has(key)) {
      if (!Array.isArray(value) || !value.every((item) => typeof item === 'string')) throw new ApiError(400);
      encoded = JSON.stringify(value);
    } else if (idKeys.has(key) || exactFields.has(key)) {
      encoded = (exactFields.get(key) || parseId)(value);
      if (encoded === null) throw new ApiError(400);
    } else {
      if (!['string', 'boolean', 'number'].includes(typeof value) && value !== null) throw new ApiError(400);
      if (typeof value === 'number' && !Number.isFinite(value)) throw new ApiError(400);
      encoded = JSON.stringify(value);
    }
    return `${JSON.stringify(key)}:${encoded}`;
  }).join(',') + '}';
}

async function requestJson(path, method = 'GET', body) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: { Accept: 'application/json', ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
      credentials: 'same-origin',
      cache: 'no-store',
      signal: AbortSignal.timeout(15000),
      ...(body === undefined ? {} : { body }),
    });
  } catch {
    throw new ApiError(0);
  }
  if (!response.ok) throw new ApiError(response.status);
  if (response.status === 204) return null;
  try {
    return parseJson(await response.text());
  } catch (error) {
    throw new ApiError(error instanceof SyntaxError ? 502 : 0);
  }
}

export function getJson(path) {
  return requestJson(path);
}

export function postJson(path, dto) {
  return requestJson(path, 'POST', serializeBody(dto));
}

export function putJson(path, dto) {
  return requestJson(path, 'PUT', serializeBody(dto));
}

export function deleteJson(path) {
  return requestJson(path, 'DELETE');
}

export function putWithoutBody(path) {
  return requestJson(path, 'PUT');
}

// TH-67: "Ver execução" opens a YouTube search in a new tab. Only the exercise name is
// sent, URL-encoded; the opener and referrer are not shared with the external site.
export function execucaoUrl(nome) {
  return `https://www.youtube.com/results?search_query=${encodeURIComponent(`${nome} execução`)}`;
}

// TH-66: botão secundário pequeno com ícone de play ("▶ Vídeo"); o nome acessível começa pelo
// texto visível (Label in Name).
export function videoLink(nome, className = 'btn btn-outline-secondary btn-sm exercicio-video') {
  const link = document.createElement('a');
  link.className = className;
  link.setAttribute('href', execucaoUrl(nome));
  link.setAttribute('target', '_blank');
  link.setAttribute('rel', 'noopener noreferrer');
  link.setAttribute('aria-label', `Vídeo: ver execução de ${nome} no YouTube (abre em nova aba)`);
  const icon = document.createElement('span');
  icon.className = 'th-icon icon-play';
  icon.setAttribute('aria-hidden', 'true');
  link.append(icon, 'Vídeo');
  return link;
}

export function parseAcademiaCode(value) {
  return parseId(value);
}

export async function login(academiaCode, email, senha) {
  const code = parseAcademiaCode(academiaCode);
  if (code === null) throw new ApiError(400);
  // Only the validated decimal is emitted as a JSON number. Strings are escaped
  // by JSON.stringify; no int64 is converted to a lossy JavaScript Number.
  const body = `{"academia_id":${code},"email":${JSON.stringify(email)},"senha":${JSON.stringify(senha)}}`;
  return requestJson('/api/auth/login', 'POST', body);
}

export async function getAuthContext() {
  const context = await getJson('/api/auth/me');
  if (!context || !['userId', 'academiaId', 'perfilId'].every((key) =>
    parseId(context[key]) !== null)) {
    throw new ApiError(502);
  }
  return context;
}

export function logout() {
  return requestJson('/api/auth/logout', 'POST');
}
