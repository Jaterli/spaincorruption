/** Respuestas de la API (corrupcion/api.py e indice.py) */

export type Granularidad = "mes" | "anio";

export interface Resumen {
  total: number;
  relevantes: number;
  historias: number;
  desde: string | null;
  hasta: string | null;
}

export interface Estado {
  estado: string;
  ultima_actualizacion: string | null;
  historico_desde: string | null;
  historico_completo: boolean;
}

export interface PuntoSerie {
  periodo: string;
  historias: number;
  noticias: number;
  carga: number;
  gravedad: number | null;
  graves: number;
  indice: number | null;
  titulares?: number | null;
  parcial?: boolean;
}

export interface PuntoCobertura {
  periodo: string;
  volumen: number | null;
  tono: number | null;
}

export interface FilaContraste {
  periodo: string;
  indice: number | null;
  casos: number | null;
  procesados: number | null;
  condenas: number | null;
  absoluciones: number | null;
  ipc: number | null;
  wgi: number | null;
}

export interface Gobierno {
  nombre: string;
  partidos: string;
  primer_mes: string;
  ultimo_mes: string;
  meses: number;
  casos: number;
  parcial: boolean;
  indice: number | null;
}

export interface AnioPartidos {
  periodo: string;
  casos: number;
  clasificados: number;
  parcial: boolean;
  partidos: Record<string, number>;
}

export interface DatoPartidoMedio {
  obs: number;
  esp: number;
  delta: number;
  margen: number;
}

export interface Medio {
  medio: string;
  noticias: number;
  inclinacion: number;
  margen: number;
  partidos: Record<string, DatoPartidoMedio>;
}

export interface Medios {
  minimo: number;
  partidos: string[];
  medios: Medio[];
}

export interface Noticia {
  titulo: string;
  url: string;
  fecha: string;
  medio: string | null;
  fuente: string;
  gravedad: number;
  fase: string | null;
  motivo: string | null;
  noticias: number;
  medios: number;
  lista_medios: string[];
  ultima?: string;
  total?: number;
}
