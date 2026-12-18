import catalogo from '@/data/catalogo.json';

export interface VarianteMedida {
  id: string;
  sku: string;
  medida: string;
  precio: number;
  precioAnterior: number | null;
  unidad: string;
  stock: number;
  imagen?: string;
  origenProductoId?: string;
}

export interface ProductoCatalogo {
  id: string;
  categoriaSlug: string;
  categoriaNombre: string;
  nombre: string;
  descripcion?: string;
  imagen?: string;
  etiqueta?: string | null;
  destacado?: boolean;
  activo?: boolean;
  subcategoria?: string;
  coloresAgrupados?: string[];
  variantes: VarianteMedida[];
}

export interface CategoriaCatalogo {
  id: string;
  slug: string;
  nombre: string;
  nombreCorto?: string;
  grupo: string;
  descripcion: string;
  imagen: string;
  orden: number;
  destacada: boolean;
}

interface CatalogoJSON {
  generado: string;
  moneda: string;
  precios: string;
  categorias: CategoriaCatalogo[];
  productos: ProductoCatalogo[];
}

const data = catalogo as unknown as CatalogoJSON;

export const CATEGORIAS: CategoriaCatalogo[] = data.categorias;
export const CATALOGO_COMPLETO: ProductoCatalogo[] = data.productos;
export const CATALOGO_GENERADO = data.generado;

export const GRUPOS = Array.from(new Set(CATEGORIAS.map((c) => c.grupo)));

export function agruparProductosPorColor(
  productos: ProductoCatalogo[]
): ProductoCatalogo[] {
  const grupos = new Map<string, ProductoCatalogo[]>();
  const independientes: ProductoCatalogo[] = [];

  for (const producto of productos) {
    const coincidencia = producto.nombre.match(
      /^(.+?)\s+Color\s+(.+)$/i
    );
    if (!coincidencia) {
      independientes.push(producto);
      continue;
    }

    const nombreBase = coincidencia[1].trim();
    const clave = nombreBase
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();
    const grupo = grupos.get(clave) ?? [];
    grupo.push(producto);
    grupos.set(clave, grupo);
  }

  const agrupados: ProductoCatalogo[] = [];
  for (const [, productosColor] of grupos) {
    const base = productosColor[0];
    const nombreBase = base.nombre.replace(/\s+Color\s+.+$/i, '').trim();
    const ordenados = [...productosColor].sort((a, b) =>
      a.nombre.localeCompare(b.nombre, 'es')
    );
    const variantes: VarianteMedida[] = [];

    for (const producto of ordenados) {
      const coincidencia = producto.nombre.match(/^.+?\s+Color\s+(.+)$/i);
      const color = coincidencia?.[1].trim() || producto.nombre;
      for (const variante of producto.variantes) {
        variantes.push({
          ...variante,
          id: `${producto.id}-color-${color}`,
          medida: color,
          imagen: producto.imagen,
          origenProductoId: producto.id,
        });
      }
    }

    agrupados.push({
      ...base,
      nombre: nombreBase,
      coloresAgrupados: ordenados.map((producto) => producto.id),
      variantes,
    });
  }

  return [...independientes, ...agrupados];
}

export function contarProductos(slug: string): number {
  return CATALOGO_COMPLETO.filter((p) => p.categoriaSlug === slug).length;
}

export function getCategoria(slug: string): CategoriaCatalogo | undefined {
  return CATEGORIAS.find((c) => c.slug === slug);
}

export function getProducto(id: string): ProductoCatalogo | undefined {
  return CATALOGO_COMPLETO.find((p) => p.id === id || p.variantes.some((v) => v.sku === id));
}

const VARIANTES_POR_ID = new Map<string, VarianteMedida>();
for (const producto of CATALOGO_COMPLETO) {
  for (const variante of producto.variantes) VARIANTES_POR_ID.set(variante.id, variante);
}

export function getVariante(id: string | null | undefined): VarianteMedida | undefined {
  return id ? VARIANTES_POR_ID.get(id) : undefined;
}

/** True si al menos una variante del catálogo tiene precio mayor que 0. */
export const HAY_PRECIOS = CATALOGO_COMPLETO.some((p) => p.variantes.some((v) => v.precio > 0));

export function productosDestacados(limite = 8): ProductoCatalogo[] {
  const destacados = CATALOGO_COMPLETO.filter((p) => p.destacado);
  if (destacados.length >= limite) return destacados.slice(0, limite);
  return [...destacados, ...CATALOGO_COMPLETO.filter((p) => !p.destacado)].slice(0, limite);
}

export function productosEnOferta(limite = 8): ProductoCatalogo[] {
  return CATALOGO_COMPLETO.filter((p) => p.variantes.some((v) => v.precioAnterior)).slice(0, limite);
}

export function formatearCLP(valor: number): string {
  return new Intl.NumberFormat('es-CL', {
    style: 'currency',
    currency: 'CLP',
    maximumFractionDigits: 0,
  }).format(Math.round(valor || 0));
}

/** Indica si un monto está pendiente de cotización (0 o vacío). */
export function sinPrecio(valor: number | null | undefined): boolean {
  return !valor || valor <= 0;
}

/** Formatea un monto; si está pendiente (0) muestra "A cotizar". */
export function formatearPrecio(valor: number | null | undefined, texto = 'A cotizar'): string {
  return sinPrecio(valor) ? texto : formatearCLP(valor as number);
}

export function calcularIva(neto: number): number {
  return Math.round(neto * 0.19);
}
