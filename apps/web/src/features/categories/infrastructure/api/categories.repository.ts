import {
  type BackendCategoryDto,
  mapCategory,
} from "@/features/review-inbox/domain/mappers";
import { HttpClient, defaultHttpClient } from "@/shared/infrastructure/http-client";
import type { Category, CategoryKind } from "../../domain/categories.model";

export interface CreateCategoryInput {
  name: string;
  kind: CategoryKind;
  parentId?: number | null;
}

export interface UpdateCategoryInput {
  name?: string;
  kind?: CategoryKind;
  isArchived?: boolean;
  parentId?: number | null;
}

interface DeleteCategoryResponseDto {
  status: string;
  deleted_id: number;
  reassigned: number;
}

export class CategoriesRepository {
  constructor(private readonly http: HttpClient = defaultHttpClient) {}

  async list(includeArchived: boolean = true): Promise<Category[]> {
    const data = await this.http.get<BackendCategoryDto[]>("/categories", {
      params: { include_archived: includeArchived },
    });
    return (data || []).map(mapCategory);
  }

  async create(input: CreateCategoryInput): Promise<Category> {
    const data = await this.http.post<BackendCategoryDto>("/categories", {
      name: input.name,
      kind: input.kind,
      parent_id: input.parentId ?? null,
    });
    return mapCategory(data);
  }

  async update(id: number, input: UpdateCategoryInput): Promise<Category> {
    const payload: Record<string, unknown> = {};
    if (input.name !== undefined) payload.name = input.name;
    if (input.kind !== undefined) payload.kind = input.kind;
    if (input.isArchived !== undefined) payload.is_archived = input.isArchived;
    if (input.parentId !== undefined) payload.parent_id = input.parentId;

    const data = await this.http.patch<BackendCategoryDto>(
      `/categories/${id}`,
      payload
    );
    return mapCategory(data);
  }

  async remove(
    id: number,
    reassignTo?: number | null
  ): Promise<{ deletedId: number; reassigned: number }> {
    const data = await this.http.delete<DeleteCategoryResponseDto>(
      `/categories/${id}`,
      {
        params:
          reassignTo !== undefined && reassignTo !== null
            ? { reassign_to: reassignTo }
            : undefined,
      }
    );
    return {
      deletedId: data.deleted_id,
      reassigned: data.reassigned,
    };
  }
}

export const defaultCategoriesRepository = new CategoriesRepository();
