import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";

export function ProjectList() {
  const { data: projects, isLoading, error } = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
  });

  if (isLoading) return <p>Загрузка...</p>;
  if (error) return <p className="error">{(error as Error).message}</p>;

  return (
    <section>
      <div className="row">
        <h2>Проекты</h2>
        <Link to="/projects/new" className="btn primary">
          Новый проект
        </Link>
      </div>
      {projects?.length === 0 && <p>Нет проектов. Создайте первый.</p>}
      <ul className="card-list">
        {projects?.map((p) => (
          <li key={p.id}>
            <Link to={`/projects/${p.id}`}>
              {p.year} — порог {p.used_threshold_rub} ₽
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function ProjectNew() {
  const qc = useQueryClient();
  const mutation = useMutation({
    mutationFn: (body: { year: number; used_threshold_rub: string; resident: boolean }) =>
      api.createProject(body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["projects"] }),
  });

  return (
    <section>
      <h2>Новый проект</h2>
      <form
        className="form"
        onSubmit={(e) => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget);
          mutation.mutate({
            year: Number(fd.get("year")),
            used_threshold_rub: String(fd.get("threshold") || "0"),
            resident: true,
          });
        }}
      >
        <label>
          Налоговый год
          <select name="year" defaultValue="2025">
            <option value="2025">2025</option>
            <option value="2024">2024</option>
          </select>
        </label>
        <label>
          Порог 13%, занятый прочими доходами (₽)
          <input name="threshold" type="text" defaultValue="0" />
        </label>
        <button type="submit" className="btn primary" disabled={mutation.isPending}>
          Создать
        </button>
      </form>
      {mutation.isSuccess && (
        <p>
          Создан проект #{mutation.data.id}.{" "}
          <Link to={`/projects/${mutation.data.id}`}>Открыть</Link>
        </p>
      )}
      {mutation.error && <p className="error">{(mutation.error as Error).message}</p>}
    </section>
  );
}
