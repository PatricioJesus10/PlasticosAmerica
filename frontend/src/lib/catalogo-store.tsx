'use client';

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {
  CATALOGO_COMPLETO,
  CATALOGO_GENERADO,
  CATEGORIAS,
  agruparProductosPorColor,
  type CategoriaCatalogo,
  type ProductoCatalogo,
  type VarianteMedida,
} from '@/lib/catalogo';

interface ActualizacionesCatalogo {
  ahora?: string;
  categorias?: CategoriaCatalogo[];
  productos?: (ProductoCatalogo & { activo?: boolean })[];
}

interface CatalogoContextValue {
  categorias: CategoriaCatalogo[];
  productos: ProductoCatalogo[];
  grupos: string[];
  hayPrecios: boolean;
  cargando: boolean;
  contarProductos: (slug: string) => number;
  getProducto: (id: string) => ProductoCatalogo | undefined;
  getVariante: (id: string | null | undefined) => VarianteMedida | undefined;
}

const CatalogoContext = createContext<CatalogoContextValue | null>(null);

const PRODUCTOS_INICIALES: ProductoCatalogo[] = agruparProductosPorColor(
  CATALOGO_COMPLETO.filter((p) => p.activo !== false)
);
const CATEGORIAS_INICIALES: CategoriaCatalogo[] = CATEGORIAS;

function aplicarCambiosCatalogo(
  anteriores: ProductoCatalogo[],
  cambios: (ProductoCatalogo & { activo?: boolean })[]
): ProductoCatalogo[] {
  let siguiente = [...anteriores];

  for (const cambio of cambios) {
    const coincidencia = cambio.nombre.match(/^(.+?)\s+Color\s+(.+)$/i);
    if (!coincidencia) {
      const indice = siguiente.findIndex((producto) => producto.id === cambio.id);
      if (cambio.activo === false) {
        if (indice >= 0) siguiente.splice(indice, 1);
      } else if (indice >= 0) {
        siguiente[indice] = cambio;
      } else {
        siguiente.push(cambio);
      }
      continue;
    }

    const nombreBase = coincidencia[1].trim();
    const clave = nombreBase
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();
    const indice = siguiente.findIndex((producto) => {
      if (producto.coloresAgrupados?.includes(cambio.id)) return true;
      const nombreGrupo = producto.nombre
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLowerCase();
      return nombreGrupo === clave;
    });

    if (indice < 0) {
      siguiente.push(cambio);
    } else if (cambio.activo === false) {
      const grupo = siguiente[indice];
      const ids = (grupo.coloresAgrupados ?? []).filter((id) => id !== cambio.id);
      const variantes = grupo.variantes.filter(
        (variante) => variante.origenProductoId !== cambio.id
      );
      if (ids.length === 0) {
        siguiente.splice(indice, 1);
      } else {
        siguiente[indice] = { ...grupo, coloresAgrupados: ids, variantes };
      }
    } else {
      const grupo = siguiente[indice];
      const color = coincidencia[2].trim();
      const variantesActuales = grupo.variantes.filter(
        (variante) => variante.origenProductoId !== cambio.id
      );
      const variantesCambio = cambio.variantes.map((variante) => ({
        ...variante,
        id: `${cambio.id}-color-${color}`,
        medida: color,
        imagen: cambio.imagen,
        origenProductoId: cambio.id,
      }));
      const ids = new Set(grupo.coloresAgrupados ?? []);
      ids.add(cambio.id);
      siguiente[indice] = {
        ...grupo,
        coloresAgrupados: Array.from(ids),
        variantes: [...variantesActuales, ...variantesCambio],
      };
    }
  }

  return agruparProductosPorColor(siguiente);
}

/**
 * Catálogo público compartido por todo el sitio.
 *
 * Parte con el catálogo incluido en la compilación (render inmediato) y en
 * cuanto carga pide al servidor los productos y categorías editados después
 * de esa fecha. Así los cambios del panel (imágenes, descripciones, precios,
 * medidas, productos nuevos o desactivados) se ven sin recompilar el frontend.
 */
export function CatalogoProvider({ children }: { children: React.ReactNode }) {
  const [productos, setProductos] = useState<ProductoCatalogo[]>(PRODUCTOS_INICIALES);
  const [categorias, setCategorias] = useState<CategoriaCatalogo[]>(CATEGORIAS_INICIALES);
  const [cargando, setCargando] = useState(true);
  const ultimoSync = useRef(CATALOGO_GENERADO);

  useEffect(() => {
    let vigente = true;
    const controller = new AbortController();

    const sincronizar = async () => {
      try {
        const url = `/api/catalogo/actualizaciones?desde=${encodeURIComponent(ultimoSync.current)}`;
        const res = await fetch(url, { signal: controller.signal, cache: 'no-store' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data: ActualizacionesCatalogo = await res.json();
        if (!vigente || !data) return;
        if (data.ahora) ultimoSync.current = data.ahora;
        if (Array.isArray(data.categorias) && data.categorias.length > 0) {
          setCategorias(data.categorias);
        }
        if (Array.isArray(data.productos)) {
          setProductos((prev) => aplicarCambiosCatalogo(prev, data.productos ?? []));
        }
      } catch {
        /* Sin conexión o error puntual: se mantiene el catálogo incluido. */
      } finally {
        if (vigente) setCargando(false);
      }
    };

    void sincronizar();
    const intervalo = window.setInterval(() => void sincronizar(), 5000);
    const sincronizacionManual = () => {
      ultimoSync.current = CATALOGO_GENERADO;
      void sincronizar();
    };
    window.addEventListener('catalogo:actualizado', sincronizacionManual);

    return () => {
      vigente = false;
      controller.abort();
      window.clearInterval(intervalo);
      window.removeEventListener('catalogo:actualizado', sincronizacionManual);
    };
  }, []);

  const mapas = useMemo(() => {
    const productosPorId = new Map<string, ProductoCatalogo>();
    const variantesPorId = new Map<string, VarianteMedida>();
    for (const p of productos) {
      productosPorId.set(p.id, p);
      for (const v of p.variantes) variantesPorId.set(v.id, v);
    }
    const categoriasPorSlug = new Map<string, CategoriaCatalogo>();
    for (const c of categorias) categoriasPorSlug.set(c.slug, c);
    return { productosPorId, variantesPorId, categoriasPorSlug };
  }, [productos, categorias]);

  const getProducto = useCallback(
    (id: string): ProductoCatalogo | undefined => {
      if (!id) return undefined;
      const directo = mapas.productosPorId.get(id);
      if (directo) return directo;
      return productos.find((p) => p.variantes.some((v) => v.sku === id));
    },
    [mapas.productosPorId, productos]
  );

  const getVariante = useCallback(
    (id: string | null | undefined): VarianteMedida | undefined =>
      id ? mapas.variantesPorId.get(id) : undefined,
    [mapas.variantesPorId]
  );

  const contarProductos = useCallback(
    (slug: string): number => {
      let total = 0;
      for (const p of productos) if (p.categoriaSlug === slug) total += 1;
      return total;
    },
    [productos]
  );

  const grupos = useMemo(() => {
    const vistos: string[] = [];
    for (const c of categorias) {
      if (c.grupo && !vistos.includes(c.grupo)) vistos.push(c.grupo);
    }
    return vistos;
  }, [categorias]);

  const hayPrecios = useMemo(
    () => productos.some((p) => p.variantes.some((v) => v.precio > 0)),
    [productos]
  );

  const value = useMemo<CatalogoContextValue>(
    () => ({
      categorias,
      productos,
      grupos,
      hayPrecios,
      cargando,
      contarProductos,
      getProducto,
      getVariante,
    }),
    [categorias, productos, grupos, hayPrecios, cargando, contarProductos, getProducto, getVariante]
  );

  return <CatalogoContext.Provider value={value}>{children}</CatalogoContext.Provider>;
}

export function useCatalogo(): CatalogoContextValue {
  const ctx = useContext(CatalogoContext);
  if (!ctx) throw new Error('useCatalogo debe usarse dentro de CatalogoProvider');
  return ctx;
}
