import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Link, NavLink, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";
import {
  ArrowDown, ArrowRight, Award, CalendarDays, Check, ChevronDown, Instagram, MapPin, Menu,
  Play, Search, ShieldCheck, Trophy, Upload, UserRound, X,
} from "lucide-react";
import { api, errorMessage, list, mediaBase } from "./api";

type User = { id: number; username: string; email?: string; phone?: string | null; first_name: string; last_name: string; role: string; is_staff: boolean; is_superuser: boolean; athlete_id: number | null; registration_status?: "PENDING" | "APPROVED" | "REJECTED" | null; must_change_password: boolean };
type Coach = {
  id: number; full_name: string; position: string; club_name: string; federation: string; bio: string;
  education: string; qualification: string; dan: string; birth_year: number | null; experience_years: number | null; achievements: string;
  phone: string; email: string; photo: string | null; interview_url: string; profile_source_url: string; athlete_count: number;
};
type Athlete = {
  id: number; full_name: string; coach: number | null; coach_name: string | null; bio: string; belt: string;
  dan: string; weight_category: string; age_category: string; started_training: string | null; profile_photo: string;
  achievements: { id: number; title: string; description: string }[]; medals_count: number;
};
type Club = {
  name: string; description: string; head_coach: number | null; head_coach_name: string | null; address: string;
  map_embed_url: string; phone: string; whatsapp_url: string; telegram_url: string; instagram_url: string;
  opening_hours: string; email: string;
};
type Competition = { id: number; title: string; date: string; venue: string; description: string; photo: string | null; results: { athlete: number; athlete_name: string; place: number | null; medal: string }[] };
type Achievement = { id: number; title: string; description: string; date: string | null; athlete_name: string | null; is_published?: boolean };
type RegistrationApplication = { id: number; first_name: string; last_name: string; phone: string | null; status: "PENDING" | "APPROVED" | "REJECTED"; created_at: string; reviewed_at: string | null; reviewed_by_name: string | null };
type RegisteredAthlete = { id: number; first_name: string; last_name: string; phone: string | null; date_joined: string };
type RegistrationSummary = { total: number; pending: number; approved: number; rejected: number };
type Media = { id: number; title: string; kind: string; category: string; file: string; external_video_url: string; description: string; author_name: string; status: string; submitted_at: string; local?: boolean };
type Schedule = { id: number; weekday_label: string; starts_at: string; ends_at: string; age_group: string; group_name: string; coach_name: string | null; venue: string };
type SessionValue = { user: User | null; loading: boolean; login: (username: string, password: string) => Promise<User>; register: (values: Record<string, string>) => Promise<User>; changePassword: (values: Record<string, string>) => Promise<User>; logout: () => void };

const SessionContext = createContext<SessionValue | null>(null);
const useSession = () => {
  const context = useContext(SessionContext);
  if (!context) throw new Error("SessionProvider is missing");
  return context;
};
const mediaUrl = (value: string) => {
  if (/^https?:\/\//i.test(value)) return value;
  if (value.startsWith("/api/v1/") || value.startsWith("/media/")) return `${mediaBase}${value}`;
  return value.startsWith("/") ? value : `${mediaBase}/${value}`;
};
const isClubManager = (user: User | null) => !!user && (user.is_superuser || user.role === "admin" || (user.username === "coach" && user.role === "coach"));
const beltLabel: Record<string, string> = { white: "Белый пояс", yellow: "Жёлтый пояс", green: "Зелёный пояс", blue: "Синий пояс", red: "Красный пояс", black: "Чёрный пояс" };
const ageCategoryLabel: Record<string, string> = { child: "Дети", junior: "Юниоры", adult: "Взрослые" };
const medalLabel: Record<string, string> = { gold: "Золото", silver: "Серебро", bronze: "Бронза" };
const mediaCategoryLabel: Record<string, string> = { training: "Тренировка", competition: "Соревнование", award: "Награждение", team: "Команда", athlete: "Спортсмены", event: "Мероприятие" };
const trainerPhone = "996709993011";
const trainerWhatsApp = `https://wa.me/${trainerPhone}?text=${encodeURIComponent("Здравствуйте! Хочу записаться на тренировку в Sport Club ALTAIR.")}`;
const clubAddress = "Школа №40, ул. Каховская, 35 · ул. Скрябина, 78/1";
const clubPhone = "0709 993 011";
const gtfAltairUrl = "https://gtf.kg/clubs/KGC0003";
const trainerPhotoFallback = "/federation-photos/IMG_1718.png";
const localArchivePhotos: Media[] = [
  ["photo_01.png", "Спортсмен ALTAIR на турнире", "competition", "Поединок и поддержка тренера на соревнованиях."],
  ["photo_02.png", "Команда на чемпионате", "team", "Спортсмены и тренер на турнире GTF."],
  ["photo_03.png", "Спортсмены клуба", "athlete", "Тренировочный портрет команды ALTAIR."],
  ["photo_04.png", "Подготовка к выступлению", "training", "Тренер помогает спортсмену перед поединком."],
  ["photo_05.png", "Поединок GTF", "competition", "Спортсмен ALTAIR выступает на татами."],
  ["photo_06.png", "Команда после тренировки", "training", "Юные спортсмены и тренеры клуба."],
  ["photo_07.png", "Спортсмены ALTAIR на чемпионате", "athlete", "Участники команды в турнирной сетке."],
  ["IMG_3357.png", "Команда ALTAIR на соревнованиях", "team", "Команда клуба на турнире GTF."],
  ["IMG_3542.png", "Тренировка команды", "training", "Спортсмены клуба на тренировке."],
  ["d83ff327-2e45-40e7-a0ce-fe6e6aead317.png", "Награждение спортсменов", "award", "Медали и результаты команды."],
  ["IMG_2415.png", "Награждение на чемпионате", "competition", "Команда на турнире Kids Championship."],
  ["IMG_3356.png", "Команда после тренировки", "training", "Спортсмены клуба вместе после занятия."],
  ["2de856ac-b41f-4f6c-8361-74e398622654.png", "Награждение GTF", "award", "Спортсмены и тренер на турнире."],
  ["9f4b8ef6-05e3-4e20-9a13-a25a23edb872.png", "Тренировка по таэквондо", "training", "Занятие команды в спортивном зале."],
  ["cb3dd10e-f3ed-477f-8b67-56db1aa42e2d.png", "Призовые места команды", "competition", "Участие в чемпионате GTF."],
  ["2f08f1f5-c522-4784-bb27-7a70be62fa45.png", "Подготовка к поединку", "training", "Разминка перед выступлением."],
].map(([file, title, category, description], index) => ({
  id: -index - 1, title, kind: "photo", category, file: `/club-photos/webp/${file.replace(/\.png$/i, ".webp")}`,
  external_video_url: "", description, author_name: "", status: "approved", submitted_at: "", local: true,
}));
const clubSchedule: Schedule[] = ([
  [0, "Понедельник", "18:30", "20:00", "Школа №40, ул. Каховская, 35"],
  [1, "Вторник", "19:00", "20:30", "ул. Скрябина, 78/1"],
  [2, "Среда", "18:30", "20:00", "Школа №40, ул. Каховская, 35"],
  [3, "Четверг", "19:00", "20:30", "ул. Скрябина, 78/1"],
  [4, "Пятница", "18:30", "20:00", "Школа №40, ул. Каховская, 35"],
  [5, "Суббота", "19:00", "20:30", "ул. Скрябина, 78/1"],
] as [number, string, string, string, string][]).map(([weekday, weekday_label, starts_at, ends_at, venue]) => ({
  id: 500 + weekday, weekday_label, starts_at, ends_at, age_group: "Общий состав", group_name: "Общий состав", coach_name: "Санжар Жакшылыков", venue,
}));

function SessionProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!localStorage.getItem("access")) { setLoading(false); return; }
    api.get("/auth/me/").then(({ data }) => setUser(data)).catch(() => setUser(null)).finally(() => setLoading(false));
  }, []);
  const value = useMemo<SessionValue>(() => ({
    user, loading,
    async login(username, password) {
      const { data } = await api.post("/auth/token/", { username, password });
      localStorage.setItem("access", data.access);
      localStorage.setItem("refresh", data.refresh);
      const me = await api.get("/auth/me/");
      setUser(me.data);
      return me.data as User;
    },
    async register(values) {
      const { data } = await api.post("/auth/register/", values);
      localStorage.setItem("access", data.access);
      localStorage.setItem("refresh", data.refresh);
      const nextUser = (await api.get("/auth/me/")).data as User;
      setUser(nextUser);
      return nextUser;
    },
    async changePassword(values) {
      const { data } = await api.post("/auth/password/change/", values);
      setUser(data);
      return data as User;
    },
    logout() {
      localStorage.removeItem("access");
      localStorage.removeItem("refresh");
      setUser(null);
    },
  }), [user, loading]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

function Header({ club }: { club: Club | null }) {
  const { user, logout } = useSession();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [open]);
  const links = [
    ["Клуб", "/about"], ["Команда", "/coaches"], ["Спортсмены", "/athletes"],
    ["Архив", "/archive"], ["Расписание", "/schedule"], ["Контакты", "/contacts"],
  ];
  return <><a className="skip-link" href="#main-content">Перейти к содержимому</a><header className="topbar">
    <Link to="/" className="brand" aria-label={`Sport Club ${club?.name || "ALTAIR"}`}><img className="brand-logo" src="/altair-logo.svg" alt="Sport Club ALTAIR" /></Link>
    <button className="mobile-menu" onClick={() => setOpen(!open)} aria-label={open ? "Закрыть меню" : "Открыть меню"} aria-expanded={open} aria-controls="primary-navigation">{open ? <X /> : <Menu />}</button>
    <nav id="primary-navigation" className={open ? "nav nav-open" : "nav"} aria-label="Основная навигация">{links.map(([label, path]) => <NavLink key={path} to={path} onClick={() => setOpen(false)}>{label}</NavLink>)}</nav>
    <div className="account-nav">{user ? <>{user.must_change_password ? <Link className="account-link" to="/change-password">Сменить пароль</Link> : <Link className="account-link" to="/dashboard"><UserRound size={16} /> Кабинет</Link>}{isClubManager(user) && <Link className="account-link coach-panel-link" to="/coach/dashboard/">Панель</Link>}<button className="logout" onClick={logout}>Выйти</button></> : <Link className="login-link" to="/login">Войти <ArrowRight size={15} /></Link>}</div>
  </header></>;
}

function PageShell({ children }: { children: React.ReactNode }) {
  const { user } = useSession();
  const location = useLocation();
  const navigate = useNavigate();
  const [club, setClub] = useState<Club | null>(null);
  useEffect(() => { api.get("/club/").then(({ data }) => setClub(data)).catch(() => setClub(null)); }, []);
  useEffect(() => {
    if (user?.must_change_password && location.pathname !== "/change-password") navigate("/change-password", { replace: true });
  }, [user, location.pathname, navigate]);
  return <><Header club={club} /><main id="main-content" tabIndex={-1}>{children}</main><Footer club={club} /></>;
}

function Footer({ club }: { club: Club | null }) {
  return <footer className="footer"><div className="container footer-grid">
    <div><Link to="/" className="brand footer-brand" aria-label={`Sport Club ${club?.name || "ALTAIR"}`}><img className="brand-logo" src="/altair-logo.svg" alt="Sport Club ALTAIR" /></Link><p className="muted">Дисциплина. Характер. Путь.</p></div>
    <div><span className="footer-label">НАВИГАЦИЯ</span><Link to="/coaches">Тренерский состав</Link><Link to="/athletes">Спортсмены</Link><Link to="/schedule">Расписание</Link></div>
    <div><span className="footer-label">КОНТАКТЫ</span><span>{club?.address || clubAddress}</span><a href={`tel:${(club?.phone || clubPhone).replace(/[^\d+]/g, "")}`}>{club?.phone || clubPhone}</a>{club?.email && <a href={`mailto:${club.email}`}>{club.email}</a>}</div>
  </div><div className="footer-bottom container"><span>© {new Date().getFullYear()} {club?.name || "ALTAIR"}</span><a href="/admin/" target="_blank" rel="noreferrer">Панель администратора <ArrowRight size={13} /></a></div></footer>;
}

function useResource<T>(path: string, params?: Record<string, string>) {
  const [data, setData] = useState<T[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const query = JSON.stringify(params ?? {});
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    list<T>(path, params).then((rows) => { if (active) setData(rows); }).catch((e) => { if (active) setError(errorMessage(e)); }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [path, query]);
  return { data, loading, error };
}

function usePagedResource<T>(path: string, params: Record<string, string>) {
  const [data, setData] = useState<T[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const query = JSON.stringify(params);
  useEffect(() => { setPage(1); }, [query]);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    api.get(path, { params: { ...params, page } })
      .then(({ data: result }) => {
        if (!active) return;
        setData(Array.isArray(result) ? result : result.results ?? []);
        setCount(Array.isArray(result) ? result.length : result.count ?? 0);
      })
      .catch((e) => { if (active) setError(errorMessage(e)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [path, query, page]);
  return { data, loading, error, page, setPage, pageCount: Math.max(1, Math.ceil(count / 12)) };
}

function Loading({ label = "Загружаем данные…" }: { label?: string }) { return <div className="loading"><span className="spinner" />{label}</div>; }
function Notice({ children, type = "error" }: { children: React.ReactNode; type?: "error" | "success" }) { return <div className={`notice ${type}`}>{children}</div>; }
function PageTitle({ eyebrow, title, lead }: { eyebrow: string; title: string; lead?: string }) { return <div className="page-title"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1>{lead && <p>{lead}</p>}</div>; }
function SectionTitle({ label, title, to }: { label: string; title: string; to?: string }) { return <div className="section-title"><div><span className="eyebrow">{label}</span><h2>{title}</h2></div>{to && <Link className="text-link" to={to}>Все разделы <ArrowRight size={15} /></Link>}</div>; }
function Empty({ children }: { children: React.ReactNode }) { return <div className="empty-state"><span className="empty-icon"><ShieldCheck /></span><p>{children}</p></div>; }
function Pagination({ page, pageCount, onPageChange }: { page: number; pageCount: number; onPageChange: (page: number) => void }) {
  if (pageCount <= 1) return null;
  return <nav className="pagination" aria-label="Страницы списка"><button className="button button-outline" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>Назад</button><span>Страница {page} из {pageCount}</span><button className="button button-outline" disabled={page >= pageCount} onClick={() => onPageChange(page + 1)}>Дальше</button></nav>;
}

function Home() {
  const [club, setClub] = useState<Club | null>(null);
  const coaches = useResource<Coach>("/coaches/");
  const trainingSchedule = useResource<Schedule>("/schedule/");
  const media = useResource<Media>("/media/", { kind: "photo", status: "approved" });
  const schedulePreview = trainingSchedule.data.length ? trainingSchedule.data : clubSchedule;
  useEffect(() => { api.get("/club/").then(({ data }) => setClub(data)).catch(() => setClub(null)); }, []);
  const coach = coaches.data.find((item) => item.position === "head") ?? coaches.data[0];
  const heroPhoto = media.data.find((item) => item.kind === "photo" && item.category === "team")
    ?? media.data.find((item) => item.kind === "photo");
  const showcasePhoto = heroPhoto ?? localArchivePhotos[5] ?? ({
    file: "/club-photos/webp/photo_06.webp",
    title: "Команда ALTAIR на турнире GTF",
    description: "Бишкек · GTF Kyrgyzstan",
    category: "team",
  });
  return <div>
    <section className={`hero${showcasePhoto ? " hero-has-image" : ""}`}><div className="hero-pattern" /><div className="container hero-layout"><div className="hero-copy">
      <div className="hero-kicker"><span /> SPORT CLUB ALTAIR <i>·</i> GTF TAEKWON-DO</div>
      <h1>СИЛА<br />ДУХА.<br /><em>СИЛА ХАРАКТЕРА.</em></h1>
      <p>{club?.description || "Путь в таэквондо начинается с первого шага. Узнайте больше о клубе, тренерах и команде ALTAIR."}</p>
      <div className="hero-actions"><a className="button button-red" href={trainerWhatsApp} target="_blank" rel="noreferrer">Записаться на тренировку <ArrowRight size={17} /></a><Link className="button button-outline" to="/athletes">Наши спортсмены <ArrowRight size={17} /></Link></div>
      <a className="scroll-hint" href="#club-content"><ArrowDown size={16} /> ЛИСТАЙТЕ ДАЛЬШЕ</a>
    </div><div className="hero-art"><div className="hero-showcase">
      {showcasePhoto ? <img className="hero-showcase-image" src={`${mediaUrl(showcasePhoto.file)}?variant=thumbnail`} alt={showcasePhoto.title} /> : <div className="hero-showcase-art" aria-hidden="true"><span>GTF · KYRGYZSTAN</span><strong>ALTAIR</strong><i>01 / TAEKWON-DO</i></div>}
      <div className="hero-showcase-shade" />
      {showcasePhoto && <div className="hero-showcase-caption"><span className="showcase-label"><i /> {showcasePhoto.category === "team" ? "КОМАНДА ALTAIR" : showcasePhoto.category === "competition" ? "ТУРНИР GTF" : "ЖИЗНЬ КЛУБА"}</span><h2>{showcasePhoto.title}</h2>{showcasePhoto.description && <p>{showcasePhoto.description}</p>}<Link to="/archive">Все фотографии <ArrowRight size={16} /></Link></div>}
      <span className="showcase-index">ALTAIR <i>／</i> KYRGYZSTAN</span>
    </div></div></div></section>
    <div className="ticker" aria-label="Направления клуба"><div><span>TAEKWON-DO</span><i>◆</i><span>DISCIPLINE</span><i>◆</i><span>SPORT CLUB ALTAIR</span><i>◆</i><span>GTF KYRGYZSTAN</span><i>◆</i><span>TEAM SPIRIT</span><i>◆</i><span>TAEKWON-DO</span></div></div>
    <section className="stats-strip" aria-label="Тренеры и занятия"><div className="container stats-grid">
      {[["Тренеры", coaches.data.length || null], ["Занятия", schedulePreview.length]].map(([label, value]) => <div className="stat-item" key={label}><strong>{value ?? "—"}</strong><span>{label}</span></div>)}
    </div></section>
    <section id="club-content" className="section container"><SectionTitle label="ЗНАКОМЬТЕСЬ" title="Команда ALTAIR" to="/coaches" />
      {coaches.loading ? <Loading /> : coaches.error ? <Notice>{coaches.error}</Notice> : coach ? <div className="feature-coach">
        <div className="coach-portrait"><img loading="lazy" decoding="async" src={coach.photo ? mediaUrl(coach.photo) : trainerPhotoFallback} alt={coach.full_name} /><div className="portrait-label">ГЛАВНЫЙ ТРЕНЕР</div></div>
        <div className="coach-story"><span className="eyebrow">ГЛАВНЫЙ ТРЕНЕР · SPORT CLUB ALTAIR</span><h3>{coach.full_name}</h3><p>{coach.bio || "Биография тренера будет дополнена клубом."}</p><div className="coach-badges">{coach.dan && <span className="badge badge-red">{coach.dan}</span>}{coach.experience_years && <span className="badge">{coach.experience_years} лет тренерского стажа</span>}{coach.birth_year && <span className="badge">{coach.birth_year} г. р.</span>}</div><div className="coach-facts">{coach.federation && <div><small>ФЕДЕРАЦИЯ</small><span>{coach.federation}</span></div>}{coach.qualification && <div><small>КВАЛИФИКАЦИЯ</small><span>{coach.qualification}</span></div>}</div><div className="coach-actions"><a className="button button-red" href={trainerWhatsApp} target="_blank" rel="noreferrer">Написать тренеру <ArrowRight size={15} /></a><Link className="text-link" to={`/coaches/${coach.id}`}>Полная биография <ArrowRight size={15} /></Link></div></div>
      </div> : <Empty>Добавьте профиль тренера, чтобы представить команду клуба.</Empty>}
    </section>
    <section className="section section-pale"><div className="container"><SectionTitle label="ТРЕНЕРСКИЙ СОСТАВ" title="Помощники тренера" to="/coaches" />{coaches.loading ? <Loading /> : coaches.data.filter((item) => item.position === "assistant").length ? <AssistantRoster assistants={coaches.data.filter((item) => item.position === "assistant").slice(0, 7)} /> : <Empty>Профили помощников появятся после добавления клубом.</Empty>}</div></section>
    <section className="section container"><SectionTitle label="РАСПИСАНИЕ" title="Тренировки ALTAIR" to="/schedule" /><p className="schedule-address"><MapPin size={16} /> {club?.address || clubAddress}</p><div className="session-cards">{schedulePreview.filter((row, index, rows) => rows.findIndex((item) => item.venue === row.venue) === index).slice(0, 2).map((row) => <article className="session-card" key={row.id}><span>{row.venue}</span><strong>{row.starts_at.slice(0, 5)}</strong><h3>{row.age_group || row.group_name}</h3><p>{row.weekday_label} · тренер: {row.coach_name}</p></article>)}</div></section>
    <section className="section section-gallery"><div className="container"><SectionTitle label="МОМЕНТЫ ALTAIR" title="Клуб в кадре" to="/archive" />{media.loading && !localArchivePhotos.length ? <Loading /> : <div className="photo-grid">{(media.data.length ? media.data : localArchivePhotos).slice(0, 4).map((item) => <Link className="photo-card" to="/archive" key={item.id}><img loading="lazy" decoding="async" src={item.local ? mediaUrl(item.file) : `${mediaUrl(item.file)}?variant=thumbnail`} alt={item.title} /><span><small>{mediaCategoryLabel[item.category] || item.category}</small><strong>{item.title}</strong><em>{item.description}</em></span></Link>)}</div>}</div></section>
    <section className="cta-band"><div className="container cta-content"><div><span className="eyebrow">ВАШ ПУТЬ НАЧИНАЕТСЯ ЗДЕСЬ</span><h2>Готовы сделать<br />первый шаг?</h2></div><a className="button button-white" href={trainerWhatsApp} target="_blank" rel="noreferrer">Написать тренеру <ArrowRight size={17} /></a></div></section>
  </div>;
}

function About() {
  const [club, setClub] = useState<Club | null>(null);
  useEffect(() => { api.get("/club/").then(({ data }) => setClub(data)).catch(() => setClub(null)); }, []);
  const coaches = useResource<Coach>("/coaches/");
  const faqs = [
    ["Как присоединиться к клубу?", "Напишите нам через форму обратной связи или свяжитесь по контактам клуба. Команда сообщит актуальные условия."],
    ["Нужно ли иметь опыт занятий?", "Подробности о наборе и группах уточняйте у клуба — актуальная информация появится на странице расписания."],
    ["Где посмотреть расписание и стоимость?", "Клуб публикует актуальное расписание и цены в соответствующих разделах сайта."],
  ];
  return <div className="container page-wrap"><PageTitle eyebrow="О КЛУБЕ" title={club?.name || "ALTAIR"} lead={club?.description || "История, команда и ценности спортивного клуба."} />
    <div className="about-layout"><div className="about-mark"><img src="/federation-photos/48ba6ce2-1e80-4722-9ed5-520f1eb29241.png" alt="Команда Sport Club ALTAIR" /><span>ALTAIR TEAM · GTF KYRGYZSTAN</span></div><div><span className="eyebrow">ПУТЬ ВОИНА</span><h2>Характер формируется<br />каждой тренировкой.</h2><p>{club?.description || "Подробная информация о клубе будет добавлена администратором."}</p><Link className="button button-red" to="/contacts">Стать частью команды <ArrowRight size={16} /></Link></div></div>
    <section className="section"><SectionTitle label="ЛЮДИ КЛУБА" title="Тренерский состав" to="/coaches" />{coaches.loading ? <Loading /> : coaches.error ? <Notice>{coaches.error}</Notice> : coaches.data.length ? <div className="coach-grid">{coaches.data.map((coach) => <CoachCard coach={coach} key={coach.id} />)}</div> : <Empty>Профили тренеров ещё не опубликованы.</Empty>}</section>
    <section className="section faq-section"><SectionTitle label="ВОПРОСЫ" title="Часто спрашивают" />{faqs.map(([question, answer]) => <details className="faq" key={question}><summary>{question}<ChevronDown size={18} /></summary><p>{answer}</p></details>)}</section>
  </div>;
}

function CoachCard({ coach }: { coach: Coach }) {
  const photo = coach.photo ? mediaUrl(coach.photo) : coach.position === "head" ? trainerPhotoFallback : "";
  return <Link to={`/coaches/${coach.id}`} className="coach-card"><div className="coach-card-image">{photo ? <img loading="lazy" decoding="async" src={photo} alt={coach.full_name} /> : <div className="portrait-placeholder"><UserRound size={58} /><span>ФОТО ТРЕНЕРА</span></div>}<span>{coach.position === "head" ? "ГЛАВНЫЙ ТРЕНЕР" : "ПОМОЩНИК ТРЕНЕРА"}</span></div><div className="coach-card-info"><h3>{coach.full_name}</h3><p>{coach.qualification || coach.federation || (coach.position === "head" ? "Главный тренер ALTAIR" : "Помощник тренера")}</p>{coach.dan && <small className="coach-card-dan">{coach.dan}</small>}<span className="text-link">Открыть профиль <ArrowRight size={14} /></span></div></Link>;
}

function AssistantRoster({ assistants }: { assistants: Coach[] }) {
  return <div className="assistant-roster">
    <figure className="assistant-roster-photo"><img src="/club-photos/webp/photo_06.webp" alt="Общая фотография команды Sport Club ALTAIR" /><figcaption><span>SPORT CLUB ALTAIR</span><strong>КОМАНДА</strong></figcaption></figure>
    <ul>{assistants.map((coach) => <li key={coach.id}><strong>{coach.full_name}</strong></li>)}</ul>
  </div>;
}
function Coaches() {
  const { data, loading, error } = useResource<Coach>("/coaches/");
  const headCoach = data.filter((coach) => coach.position === "head");
  const assistants = data.filter((coach) => coach.position !== "head");
  return <div className="container page-wrap"><PageTitle eyebrow="КОМАНДА ALTAIR" title="Тренерский состав" lead="Тренеры клуба и их профили. Данные и фотографии публикуются клубом." />{loading ? <Loading /> : error ? <Notice>{error}</Notice> : data.length ? <>{headCoach.length > 0 && <section className="section-inner"><SectionTitle label="РУКОВОДСТВО КЛУБА" title="Главный тренер" /><div className="coach-grid">{headCoach.map((coach) => <CoachCard key={coach.id} coach={coach} />)}</div></section>}{assistants.length > 0 && <section className="section-inner"><SectionTitle label="КОМАНДА ТРЕНЕРОВ" title="Помощники тренера" /><AssistantRoster assistants={assistants} /></section>}</> : <Empty>Профили тренеров ещё не опубликованы.</Empty>}</div>;
}

function CoachDetail() {
  const { id } = useParams();
  const [coach, setCoach] = useState<Coach | null>(null);
  const [error, setError] = useState("");
  const sessions = useResource<Schedule>("/schedule/", id ? { coach: id } : undefined);
  useEffect(() => { api.get(`/coaches/${id}/`).then(({ data }) => setCoach(data)).catch((e) => setError(errorMessage(e))); }, [id]);
  if (error) return <div className="container page-wrap"><Notice>{error}</Notice></div>;
  if (!coach) return <div className="container page-wrap"><Loading /></div>;
  if (coach.position !== "head") return <div className="container page-wrap"><Link className="back-link" to="/coaches">← К помощникам тренера</Link><PageTitle eyebrow="ПОМОЩНИК ТРЕНЕРА" title={coach.full_name} /></div>;
  return <div className="container page-wrap">
    <Link className="back-link" to="/coaches">← Все тренеры</Link>
    <div className="profile-layout">
      <div className="profile-photo">{coach.photo ? <img loading="eager" src={mediaUrl(coach.photo)} alt={coach.full_name} /> : coach.position === "head" ? <img loading="eager" src={trainerPhotoFallback} alt={coach.full_name} /> : <><img loading="eager" src="/club-photos/webp/photo_06.webp" alt="Общая фотография команды ALTAIR" /><span className="profile-photo-note">ОБЩАЯ ФОТОГРАФИЯ КОМАНДЫ</span></>}</div>
      <div className="profile-info">
        <span className="eyebrow">{coach.position === "head" ? "ГЛАВНЫЙ ТРЕНЕР" : "ПОМОЩНИК ТРЕНЕРА"}</span>
        <h1>{coach.full_name}</h1>
        <p className="profile-lead">{coach.bio || "Биография будет заполнена тренером или администратором."}</p>
        <div className="profile-facts">{[
          ["Федерация", coach.federation], ["Образование", coach.education], ["Квалификация", coach.qualification],
          ["Дан", coach.dan], ["Тренерский стаж", coach.experience_years ? `${coach.experience_years} лет` : ""],
          ["Год рождения", coach.birth_year ? `${coach.birth_year} г.` : ""],
          ["Спортсменов в клубе", coach.athlete_count ? String(coach.athlete_count) : ""],
        ].filter(([, value]) => value).map(([label, value]) => <div key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
        {coach.achievements && <div className="profile-bio"><h2>Достижения</h2><p>{coach.achievements}</p></div>}
        {coach.profile_source_url && <p><a className="text-link" href={coach.profile_source_url} target="_blank" rel="noreferrer">Источник профиля GTF <ArrowRight size={14} /></a></p>}
        <div className="coach-actions"><a className="button button-red" href={coach.phone ? `https://wa.me/${coach.phone.replace(/\D/g,"").replace(/^8/,"")}?text=${encodeURIComponent("Здравствуйте! Хочу записаться на тренировку в Sport Club ALTAIR.")}` : trainerWhatsApp} target="_blank" rel="noreferrer">Написать тренеру <ArrowRight size={15} /></a>{coach.phone && <a className="button button-outline" href={`tel:${coach.phone.replace(/[^\d+]/g,"")}`}>{coach.phone}</a>}{coach.interview_url && <a className="button button-outline" href={coach.interview_url} target="_blank" rel="noreferrer"><Play size={16} /> Смотреть интервью</a>}</div>
      </div>
    </div>
    <section className="section-inner"><SectionTitle label="ГРУППЫ ТРЕНЕРА" title="Расписание занятий" />{sessions.loading ? <Loading /> : sessions.error ? <Notice>{sessions.error}</Notice> : sessions.data.length ? <div className="session-cards">{sessions.data.map((item) => <article className="session-card" key={item.id}><span>{item.weekday_label}</span><strong>{item.starts_at.slice(0, 5)} — {item.ends_at.slice(0, 5)}</strong><p>{item.age_group || item.group_name || "Группа ALTAIR"}</p><small>{item.venue}</small></article>)}</div> : <Empty>Расписание тренера пока не опубликовано.</Empty>}</section>
  </div>;
}

function AthleteCard({ athlete }: { athlete: Athlete }) {
  return <Link to={`/athletes/${athlete.id}`} className="athlete-card"><div className="athlete-photo">{athlete.profile_photo ? <img loading="lazy" decoding="async" src={mediaUrl(athlete.profile_photo)} alt={athlete.full_name} /> : <div className="portrait-placeholder"><UserRound size={54} /><span>ФОТО СПОРТСМЕНА</span></div>}<span>{athlete.belt ? beltLabel[athlete.belt] || athlete.belt : "СПОРТСМЕН ALTAIR"}</span></div><div className="athlete-info"><h3>{athlete.full_name}</h3><p>{athlete.coach_name || "Спортсмен клуба"}</p><div className="athlete-meta">{athlete.age_category && <span>{ageCategoryLabel[athlete.age_category] || athlete.age_category}</span>}{athlete.weight_category && <span>{athlete.weight_category}</span>}{<span className="medal-count"><Trophy size={13} /> {athlete.medals_count} мед.</span>}</div>{athlete.achievements[0] && <small className="athlete-achievement">{athlete.achievements[0].title}</small>}</div></Link>;
}

function Athletes() {
  const [search, setSearch] = useState("");
  const [belt, setBelt] = useState("");
  const [age, setAge] = useState("");
  const [weight, setWeight] = useState("");
  const [coach, setCoach] = useState("");
  const [ordering, setOrdering] = useState("user__last_name");
  const coaches = useResource<Coach>("/coaches/");
  const athletes = usePagedResource<Athlete>("/athletes/", {
    ...(search && { search }), ...(belt && { belt }), ...(age && { age_category: age }),
    ...(weight && { weight_category: weight }), ...(coach && { coach }), ordering,
  });
  return <div className="container page-wrap"><PageTitle eyebrow="КОМАНДА ALTAIR" title="Спортсмены" lead="Знакомьтесь с командой и следите за достижениями спортсменов." /><aside className="gtf-athlete-callout"><div><strong>Команда ALTAIR на сайте GTF</strong><p>На официальном сайте федерации можно посмотреть команду ALTAIR и учеников клуба.</p></div><a className="button button-red" href={gtfAltairUrl} target="_blank" rel="noreferrer">Посмотреть на сайте GTF <ArrowRight size={16} /></a></aside>
    <div className="filters"><label className="search-field"><Search size={17} /><input placeholder="Имя, тренер или достижение" value={search} onChange={(e) => setSearch(e.target.value)} /></label>
      <select aria-label="Пояс" value={belt} onChange={(e) => setBelt(e.target.value)}><option value="">Все пояса</option>{Object.entries(beltLabel).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select>
      <select aria-label="Возрастная категория" value={age} onChange={(e) => setAge(e.target.value)}><option value="">Все категории</option><option value="child">Дети</option><option value="junior">Юниоры</option><option value="adult">Взрослые</option></select>
      <select aria-label="Тренер" value={coach} onChange={(e) => setCoach(e.target.value)}><option value="">Все тренеры</option>{coaches.data.map((item) => <option value={item.id} key={item.id}>{item.full_name}</option>)}</select>
      <input className="filter-weight" placeholder="Весовая категория" value={weight} onChange={(e) => setWeight(e.target.value)} />
      <select aria-label="Сортировка" value={ordering} onChange={(e) => setOrdering(e.target.value)}><option value="user__last_name">По имени</option><option value="-started_training">Дольше в клубе</option><option value="started_training">Недавно в клубе</option></select>
    </div>
    {athletes.loading ? <Loading /> : athletes.error ? <Notice>{athletes.error}</Notice> : athletes.data.length ? <><div className="athlete-grid">{athletes.data.map((athlete) => <AthleteCard athlete={athlete} key={athlete.id} />)}</div><Pagination page={athletes.page} pageCount={athletes.pageCount} onPageChange={athletes.setPage} /></> : <Empty>Спортсмены не найдены. Профили появятся после публикации клубом.</Empty>}
  </div>;
}

function AthleteDetail() {
  const { id } = useParams();
  const [athlete, setAthlete] = useState<Athlete | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api.get(`/athletes/${id}/`).then(({ data }) => setAthlete(data)).catch((e) => setError(errorMessage(e))); }, [id]);
  if (error) return <div className="container page-wrap"><Notice>{error}</Notice></div>;
  if (!athlete) return <div className="container page-wrap"><Loading /></div>;
  return <div className="container page-wrap"><Link className="back-link" to="/athletes">← Все спортсмены</Link><div className="profile-layout"><div className="profile-photo">{athlete.profile_photo ? <img src={mediaUrl(athlete.profile_photo)} alt={athlete.full_name} /> : <div className="portrait-placeholder"><UserRound size={90} /></div>}</div><div className="profile-info"><span className="eyebrow">СПОРТСМЕН ALTAIR</span><h1>{athlete.full_name}</h1>{athlete.bio && <p className="profile-lead">{athlete.bio}</p>}<div className="profile-facts">{[
    ["Пояс", beltLabel[athlete.belt] || athlete.belt], ["Дан", athlete.dan], ["Тренер", athlete.coach_name],
    ["Категория", athlete.age_category], ["Весовая категория", athlete.weight_category], ["В клубе с", athlete.started_training],
  ].filter(([, value]) => value).map(([label, value]) => <div key={label}><span>{label}</span><strong>{value}</strong></div>)}<div><span>Медали</span><strong>{athlete.medals_count}</strong></div></div>{athlete.achievements.length > 0 && <div className="profile-bio"><h2>Достижения</h2>{athlete.achievements.map((item) => <article className="achievement-line" key={item.id}><Award /><div><strong>{item.title}</strong><p>{item.description}</p></div></article>)}</div>}</div></div></div>;
}

function CompetitionCard({ item }: { item: Competition }) {
  return <article className="competition-card">{item.photo ? <img src={mediaUrl(item.photo)} alt={item.title} /> : <div className="competition-placeholder"><Trophy size={45} /></div>}<div className="competition-content"><span className="eyebrow">{new Date(item.date).toLocaleDateString("ru-RU")}</span><h3>{item.title}</h3>{item.venue && <p><MapPin size={14} /> {item.venue}</p>}{item.description && <p>{item.description}</p>}{item.results.length > 0 && <details><summary>Результаты · {item.results.length}<ChevronDown size={16} /></summary>{item.results.map((result, index) => <div className="result-row" key={`${result.athlete_name}-${index}`}><span>{result.athlete_name}</span><strong>{result.medal ? medalLabel[result.medal] : result.place ? `${result.place} место` : "Участник"}</strong></div>)}</details>}</div></article>;
}

function Competitions() {
  const { data, loading, error } = useResource<Competition>("/competitions/");
  const standings = useMemo(() => {
    const totals = new Map<number, { name: string; gold: number; silver: number; bronze: number }>();
    data.forEach((competition) => competition.results.forEach((result) => {
      if (!result.medal) return;
      const current = totals.get(result.athlete) ?? { name: result.athlete_name, gold: 0, silver: 0, bronze: 0 };
      if (result.medal === "gold") current.gold += 1;
      if (result.medal === "silver") current.silver += 1;
      if (result.medal === "bronze") current.bronze += 1;
      totals.set(result.athlete, current);
    }));
    return [...totals.entries()].map(([id, medals]) => ({ id, ...medals })).sort((a, b) => b.gold - a.gold || b.silver - a.silver || b.bronze - a.bronze);
  }, [data]);
  return <div className="container page-wrap"><PageTitle eyebrow="НАШ ПУТЬ" title="Соревнования" lead="Турниры, результаты и спортивные события клуба." />{loading ? <Loading /> : error ? <Notice>{error}</Notice> : data.length ? <>{standings.length > 0 && <section className="section-inner"><SectionTitle label="РЕЗУЛЬТАТЫ КОМАНДЫ" title="Медальный зачёт" /><div className="table-wrap"><table><thead><tr><th>Спортсмен</th><th>Золото</th><th>Серебро</th><th>Бронза</th></tr></thead><tbody>{standings.map((row) => <tr key={row.id}><td>{row.name}</td><td>{row.gold}</td><td>{row.silver}</td><td>{row.bronze}</td></tr>)}</tbody></table></div></section>}<div className="section-inner"><div className="competition-grid">{data.map((item) => <CompetitionCard key={item.id} item={item} />)}</div></div></> : <Empty>Соревнования будут опубликованы после добавления результатов клубом.</Empty>}</div>;
}

function Achievements() {
  const { data, loading, error } = useResource<Achievement>("/achievements/");
  return <div className="container page-wrap"><PageTitle eyebrow="ИСТОРИЯ ALTAIR" title="Достижения" lead="Победы и важные этапы команды." />{loading ? <Loading /> : error ? <Notice>{error}</Notice> : data.length ? <div className="achievement-grid achievement-grid-light">{data.map((item) => <article className="achievement-card" key={item.id}><Award /><span>{item.date || "Клуб ALTAIR"}</span><h3>{item.title}</h3>{item.athlete_name && <small>{item.athlete_name}</small>}<p>{item.description}</p></article>)}</div> : <Empty>Достижения клуба появятся после публикации.</Empty>}</div>;
}

function MediaPage() {
  const { user } = useSession();
  const [kind, setKind] = useState("photo");
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [selectedPhoto, setSelectedPhoto] = useState<Media | null>(null);
  const media = usePagedResource<Media>("/media/", { kind, status: "approved", ...(category && { category }), ...(search && { search }) });
  const archiveItems = [...media.data, ...(kind === "photo" ? localArchivePhotos.filter((item) =>
    (!category || item.category === category) && (!search || `${item.title} ${item.description}`.toLowerCase().includes(search.toLowerCase()))
  ) : [])];
  return <div className="container page-wrap"><PageTitle eyebrow="АРХИВ ALTAIR" title="Архив клуба" lead="Фотографии и видео тренировок, соревнований и событий клуба." />{isClubManager(user) && <Link className="text-link archive-manage-link" to="/coach/dashboard/">Управление архивом <ArrowRight size={15} /></Link>}<div className="tabs"><button className={kind === "photo" ? "active" : ""} onClick={() => setKind("photo")}>Фотографии</button><button className={kind === "video" ? "active" : ""} onClick={() => setKind("video")}>Видео</button></div><div className="filters"><label className="search-field"><Search size={17} /><input placeholder="Поиск по названию" value={search} onChange={(e) => setSearch(e.target.value)} /></label><select aria-label="Категория архива" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">Все категории</option><option value="training">Тренировки</option><option value="competition">Соревнования</option><option value="award">Награждения</option><option value="team">Команда</option><option value="athlete">Спортсмены</option><option value="event">Мероприятия</option></select></div>{media.loading && (kind === "video" || !localArchivePhotos.length) ? <Loading /> : archiveItems.length ? <><div className="media-grid">{archiveItems.map((item, index) => <article className="media-card" key={item.id}>{item.kind === "photo" ? <button className="archive-photo-button" onClick={() => setSelectedPhoto(item)} aria-label={`Открыть фотографию: ${item.title}`}><img loading={index < 3 ? "eager" : "lazy"} decoding="async" src={item.local ? mediaUrl(item.file) : `${mediaUrl(item.file)}?variant=thumbnail`} alt={item.title} /></button> : item.file ? <video controls preload="metadata" src={mediaUrl(item.file)} /> : item.external_video_url ? <a className="external-video" href={item.external_video_url} target="_blank" rel="noreferrer"><Play size={28} /> Смотреть видео</a> : null}<div><span>{item.local ? "Архив клуба" : `${new Date(item.submitted_at).toLocaleDateString("ru-RU")} · ${mediaCategoryLabel[item.category] || item.category}`}</span><h3>{item.title}</h3><p>{item.description}</p></div></article>)}</div><Pagination page={media.page} pageCount={media.pageCount} onPageChange={media.setPage} /></> : media.error ? <Notice>{media.error}</Notice> : <Empty>Опубликованные материалы появятся после проверки администратором или тренером.</Empty>}{selectedPhoto && <div className="archive-lightbox" role="dialog" aria-modal="true" aria-label={selectedPhoto.title} onClick={() => setSelectedPhoto(null)}><button className="archive-lightbox-close" aria-label="Закрыть" onClick={() => setSelectedPhoto(null)}><X /></button><img src={mediaUrl(selectedPhoto.file)} alt={selectedPhoto.title} onClick={(event) => event.stopPropagation()} /><p>{selectedPhoto.title}</p></div>}</div>;
}

function SubmissionForm({ onUploaded }: { onUploaded?: () => void }) {
  const { user } = useSession();
  const [athleteSearch, setAthleteSearch] = useState("");
  const [selectedAthlete, setSelectedAthlete] = useState<{ id: number; name: string } | null>(null);
  const athletes = useResource<Athlete>("/athletes/", {
    page_size: "100",
    ...(athleteSearch && { search: athleteSearch }),
  });
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [files, setFiles] = useState<File[]>([]);
  const [progress, setProgress] = useState<{ id: number; name: string; status: string }[]>([]);
  const previews = useMemo(() => files.map((file) => ({ file, url: URL.createObjectURL(file) })), [files]);
  useEffect(() => () => previews.forEach(({ url }) => URL.revokeObjectURL(url)), [previews]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    if (!files.length) {
      setMessage("Выберите хотя бы один файл.");
      return;
    }
    const formData = new FormData(form);
    const title = String(formData.get("title") || "").trim();
    const description = String(formData.get("description") || "");
    const category = String(formData.get("category") || "training");
    const athlete = selectedAthlete ? String(selectedAthlete.id) : "";
    const uploads = files.map((file, id) => ({ id, name: file.name, file, status: "В очереди" }));
    setProgress(uploads.map(({ id, name, status }) => ({ id, name, status })));
    setBusy(true);
    setMessage("");
    let next = 0;
    let succeeded = 0;
    let failed = 0;
    const uploadNext = async () => {
      while (next < uploads.length) {
        const upload = uploads[next++];
        setProgress((current) => current.map((item) => item.id === upload.id ? { ...item, status: "Загружается" } : item));
        const data = new FormData();
        data.append("title", title ? `${title} — ${upload.file.name}`.slice(0, 200) : upload.file.name.slice(0, 200));
        data.append("kind", upload.file.type.startsWith("video/") || /\.(mp4|mov|webm)$/i.test(upload.file.name) ? "video" : "photo");
        data.append("category", category);
        data.append("description", description);
        data.append("file", upload.file);
        if (athlete) data.append("athlete", athlete);
        try {
          await api.post("/media/", data, {
            timeout: 300000,
            onUploadProgress: (event) => {
              if (!event.total) return;
              const percent = Math.round((event.loaded / event.total) * 100);
              setProgress((current) => current.map((item) => item.id === upload.id ? { ...item, status: `Загрузка ${percent}%` } : item));
            },
          });
          succeeded += 1;
          setProgress((current) => current.map((item) => item.id === upload.id ? { ...item, status: "Отправлено на проверку" } : item));
        } catch (error) {
          failed += 1;
          setProgress((current) => current.map((item) => item.id === upload.id ? { ...item, status: errorMessage(error) } : item));
        }
      }
    };
    try {
      await Promise.all(Array.from({ length: Math.min(2, uploads.length) }, () => uploadNext()));
      setMessage(`Завершено: ${succeeded} загружено, ${failed} с ошибкой. Новые материалы ожидают модерации.`);
      if (succeeded) {
        setFiles([]);
        onUploaded?.();
      }
    } finally {
      setBusy(false);
    }
  }
  if (!user) return <div className="submit-callout"><span>ЕСТЬ ЧТО ДОБАВИТЬ?</span><p>Войдите в личный кабинет, чтобы отправить фото или видео на модерацию.</p><Link className="button button-outline" to="/login">Войти <ArrowRight size={15} /></Link></div>;
  return <details className="submission"><summary><Upload size={17} /> Массовая загрузка фото и видео <ChevronDown size={16} /></summary><p className="submission-help">Выберите несколько файлов — каждый будет загружен отдельно в облако и отправлен на модерацию. Не более 50 МБ на файл.</p><form onSubmit={submit} className="form-grid">
    <label>Общее название<input name="title" maxLength={160} placeholder="Например, Турнир GTF" /></label>
    <label>Найти спортсмена<input value={athleteSearch} onChange={(event) => setAthleteSearch(event.target.value)} placeholder="Имя или фамилия" /></label>
    <label>Профиль спортсмена<select value={selectedAthlete?.id ?? ""} onChange={(event) => {
      const option = athletes.data.find((item) => item.id === Number(event.target.value));
      setSelectedAthlete(option ? { id: option.id, name: option.full_name } : null);
    }}><option value="">Без привязки к профилю</option>{selectedAthlete && !athletes.data.some((item) => item.id === selectedAthlete.id) && <option value={selectedAthlete.id}>{selectedAthlete.name}</option>}{athletes.data.map((athlete) => <option value={athlete.id} key={athlete.id}>{athlete.full_name}</option>)}</select></label>
    <label>Категория<select name="category" defaultValue="training"><option value="training">Тренировка</option><option value="competition">Соревнование</option><option value="award">Награждение</option><option value="team">Команда</option><option value="athlete">Спортсмены</option><option value="event">Мероприятие</option></select></label>
    <label className="file-picker">Фотографии и видео<input name="files" type="file" multiple required accept="image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm" onChange={(event) => {
      const selected = Array.from(event.currentTarget.files ?? []);
      const tooLarge = selected.find((file) => file.size > 50 * 1024 * 1024);
      if (tooLarge) {
        setMessage(`${tooLarge.name}: максимальный размер файла — 50 МБ.`);
        setFiles([]);
      } else {
        setMessage("");
        setFiles(selected);
      }
    }} /></label>
    <label className="form-wide">Подпись / описание<textarea name="description" rows={3} maxLength={5000} /></label>
    {previews.length > 0 && <div className="upload-preview-grid form-wide">{previews.map(({ file, url }, index) => <div className="upload-preview" key={`${file.name}-${index}`}>{file.type.startsWith("video/") ? <video src={url} controls preload="metadata" /> : <img src={url} alt={`Предпросмотр ${file.name}`} loading="lazy" />}<span title={file.name}>{file.name}</span></div>)}</div>}
    <button className="button button-red" disabled={busy || files.length === 0}>{busy ? "Загружаем файлы…" : `Отправить ${files.length || ""} файлов на модерацию`} <Upload size={15} /></button>
  </form>{message && <Notice type={message.startsWith("Завершено:") && message.includes(", 0 с ошибкой.") ? "success" : "error"}>{message}</Notice>}{progress.length > 0 && <ul className="upload-progress">{progress.map((item) => <li key={item.id}><span>{item.name}</span><strong>{item.status}</strong></li>)}</ul>}</details>;
}

function Schedule() {
  const { data, loading } = useResource<Schedule>("/schedule/");
  const sessions = data.length ? data : clubSchedule;
  return <div className="container page-wrap"><PageTitle eyebrow="ТРЕНИРОВОЧНЫЙ ПРОЦЕСС" title="Расписание тренировок" lead="Школа №40 · пн, ср, пт — 18:30. Ул. Скрябина, 78/1 · вт, чт, сб — 19:00." />
    <section className="section-inner"><SectionTitle label="РАСПИСАНИЕ" title="Общие тренировки" />{loading && !data.length ? <Loading /> : sessions.length ? <div className="table-wrap"><table><thead><tr><th>День</th><th>Время</th><th>Группа</th><th>Тренер</th><th>Зал</th></tr></thead><tbody>{sessions.map((row) => <tr key={row.id}><td>{row.weekday_label}</td><td>{row.starts_at.slice(0, 5)} — {row.ends_at.slice(0, 5)}</td><td>{row.age_group || row.group_name || "—"}</td><td>{row.coach_name || "—"}</td><td>{row.venue || "—"}</td></tr>)}</tbody></table></div> : <Empty>Расписание ещё не опубликовано.</Empty>}</section>
  </div>;
}

function Contacts() {
  const [club, setClub] = useState<Club | null>(null);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const address = club?.address || clubAddress;
  const phone = club?.phone || clubPhone;
  useEffect(() => { api.get("/club/").then(({ data }) => setClub(data)).catch(() => setClub(null)); }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    setBusy(true);
    setError("");
    try {
      await api.post("/contact/", Object.fromEntries(form.entries()));
      setSent(true);
      formElement.reset();
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }
  return <div className="container page-wrap"><PageTitle eyebrow="НА СВЯЗИ" title="Контакты" lead="Свяжитесь с клубом — мы ответим на ваш вопрос." /><div className="contact-layout"><div className="contact-info">
    <div className="contact-item"><MapPin /><div><span>АДРЕС</span><p>{address}</p></div></div>
    <div className="contact-item"><UserRound /><div><span>ТЕЛЕФОН</span><a href={`tel:${phone.replace(/[^\d+]/g, "")}`}>{phone}</a></div></div>
    {club?.email && <div className="contact-item"><ArrowRight /><div><span>EMAIL</span><a href={`mailto:${club.email}`}>{club.email}</a></div></div>}
    {club?.opening_hours && <div className="contact-item"><CalendarDays /><div><span>ВРЕМЯ РАБОТЫ</span><p>{club.opening_hours}</p></div></div>}
    <div className="social-links"><a href={club?.whatsapp_url || trainerWhatsApp} target="_blank" rel="noreferrer">WhatsApp <ArrowRight size={14} /></a>{club?.telegram_url && <a href={club.telegram_url} target="_blank" rel="noreferrer">Telegram <ArrowRight size={14} /></a>}{club?.instagram_url && <a href={club.instagram_url} target="_blank" rel="noreferrer"><Instagram size={16} /> Instagram</a>}</div>
    {club?.map_embed_url && <iframe className="map-frame" title="Карта клуба" src={club.map_embed_url} loading="lazy" referrerPolicy="no-referrer" />}
  </div><form className="contact-form" onSubmit={submit}><span className="eyebrow">ОБРАТНАЯ СВЯЗЬ</span><h2>Напишите нам</h2>{sent && <Notice type="success">Сообщение отправлено. Спасибо!</Notice>}{error && <Notice>{error}</Notice>}<label>Ваше имя<input name="name" required maxLength={120} /></label><label>Email<input name="email" type="email" required /></label><label>Сообщение<textarea name="message" rows={5} required maxLength={3000} /></label><button className="button button-red" disabled={busy}>{busy ? "Отправляем…" : "Отправить сообщение"} <ArrowRight size={15} /></button><small>Отправляя форму, вы соглашаетесь на обработку данных для ответа на обращение.</small></form></div></div>;
}

function AuthPage({ mode }: { mode: "login" | "register" }) {
  const navigate = useNavigate();
  const { login, register } = useSession();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string, string>;
    setBusy(true);
    setError("");
    try {
      if (mode === "register") {
        await register(values);
        navigate("/dashboard", { state: { registrationSubmitted: true } });
      }
      else {
        const nextUser = await login(values.username, values.password);
        navigate(nextUser.must_change_password ? "/change-password" : isClubManager(nextUser) ? "/coach/dashboard/" : "/dashboard");
      }
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }
  return <div className="auth-page"><div className="auth-panel"><Link to="/" className="brand"><span>SPORT CLUB ALTAIR<small>GTF TAEKWON-DO · KYRGYZSTAN</small></span></Link><span className="eyebrow">{mode === "login" ? "С ВОЗВРАЩЕНИЕМ" : "СТАНЬ ЧАСТЬЮ КОМАНДЫ"}</span><h1>{mode === "login" ? "Войти в кабинет" : "Регистрация"}</h1>{error && <Notice>{error}</Notice>}
    <form onSubmit={submit} className="auth-form">
      {mode === "register" && <><label>Имя<input name="first_name" required autoComplete="given-name" maxLength={150} /></label><label>Фамилия<input name="last_name" required autoComplete="family-name" maxLength={150} /></label><label>Номер телефона<input name="phone" type="tel" required autoComplete="tel" maxLength={32} placeholder="+996 700 123 456" /></label><label>Пароль<input name="password" type="password" required autoComplete="new-password" minLength={8} /></label><label>Повторите пароль<input name="password_confirm" type="password" required autoComplete="new-password" minLength={8} /></label></>}
      {mode === "login" && <><label>Телефон или логин<input name="username" required autoComplete="username" /></label><label>Пароль<input name="password" type="password" required autoComplete="current-password" /></label></>}
      <button className="button button-red" disabled={busy}>{busy ? "Подождите…" : mode === "register" ? "Отправить заявку" : "Войти"} <ArrowRight size={15} /></button>
    </form>
    <p>{mode === "login" ? "Ещё нет заявки?" : "Уже зарегистрированы?"} <Link to={mode === "login" ? "/register" : "/login"}>{mode === "login" ? "Зарегистрироваться" : "Войти"}</Link></p><small>{mode === "register" ? "После отправки заявки вы сможете войти и следить за её статусом. Доступ спортсмена откроется после одобрения." : "После одобрения заявки откроется личный кабинет спортсмена."}</small></div></div>;
}

function ChangePasswordPage() {
  const { user, changePassword, logout } = useSession();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await changePassword(Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string, string>);
      navigate("/coach/dashboard/", { replace: true });
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }
  if (!user) return <div className="container page-wrap"><PageTitle eyebrow="ВХОД" title="Сначала войдите в аккаунт тренера" /><Link className="text-link" to="/login">Перейти ко входу <ArrowRight size={15} /></Link></div>;
  return <div className="auth-page"><div className="auth-panel"><Link to="/" className="brand"><span>SPORT CLUB ALTAIR<small>ПАНЕЛЬ ТРЕНЕРА</small></span></Link><span className="eyebrow">ПЕРВЫЙ ВХОД</span><h1>Задайте новый пароль</h1><p>Временный пароль нужно заменить перед продолжением.</p>{error && <Notice>{error}</Notice>}<form onSubmit={submit} className="auth-form"><label>Временный пароль<input name="current_password" type="password" required autoComplete="current-password" /></label><label>Новый пароль<input name="new_password" type="password" required minLength={8} autoComplete="new-password" /></label><label>Повторите новый пароль<input name="password_confirm" type="password" required minLength={8} autoComplete="new-password" /></label><button className="button button-red" disabled={busy}>{busy ? "Сохранение…" : "Сохранить новый пароль"}</button></form><button className="text-link" type="button" onClick={logout}>Выйти</button></div></div>;
}

function PrivateMediaPreview({ item }: { item: Media }) {
  const [source, setSource] = useState("");
  useEffect(() => {
    let active = true;
    let objectUrl = "";
    api.get(mediaUrl(item.file), { responseType: "blob" }).then(({ data }) => {
      objectUrl = URL.createObjectURL(data);
      if (active) setSource(objectUrl);
      else URL.revokeObjectURL(objectUrl);
    }).catch(() => setSource(""));
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [item.file]);
  if (!source) return <div className="moderation-preview"><span>Предпросмотр недоступен</span></div>;
  return item.kind === "video"
    ? <video className="moderation-preview" controls preload="metadata" src={source} />
    : <img className="moderation-preview" src={source} alt={item.title} />;
}

function ArchiveManager({ externalReloadKey }: { externalReloadKey: number }) {
  const [items, setItems] = useState<Media[]>([]);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageCount, setPageCount] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError("");
      api.get("/media/", { params: { page, page_size: 12, ...(search.trim() ? { search: search.trim() } : {}) } })
        .then(({ data }) => {
          if (!active) return;
          setItems(data.results ?? data);
          setPageCount(data.count ? Math.ceil(data.count / 12) : 1);
        })
        .catch((e) => { if (active) setError(errorMessage(e)); })
        .finally(() => { if (active) setLoading(false); });
    }, search.trim() ? 250 : 0);
    return () => { active = false; window.clearTimeout(timer); };
  }, [page, search, reloadKey, externalReloadKey]);

  async function save(event: FormEvent<HTMLFormElement>, item: Media) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const replacement = form.get("file");
    if (replacement instanceof File && replacement.size === 0) form.delete("file");
    setBusyId(item.id);
    setError("");
    setNotice("");
    try {
      await api.patch(`/media/${item.id}/`, form);
      setNotice("Изменения сохранены.");
      setReloadKey((value) => value + 1);
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusyId(null); }
  }

  async function remove(item: Media) {
    if (!window.confirm(`Удалить материал «${item.title}»?`)) return;
    setBusyId(item.id);
    setError("");
    setNotice("");
    try {
      await api.delete(`/media/${item.id}/`);
      setNotice("Материал удалён из архива.");
      setReloadKey((value) => value + 1);
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusyId(null); }
  }

  async function moderate(item: Media, status: "approved" | "rejected") {
    setBusyId(item.id);
    setError("");
    setNotice("");
    try {
      await api.post(`/media/${item.id}/moderate/`, { status });
      setNotice(status === "approved" ? "Материал опубликован." : "Материал отклонён.");
      setReloadKey((value) => value + 1);
    } catch (e) { setError(errorMessage(e)); }
    finally { setBusyId(null); }
  }

  return <div className="archive-manager">
    <div className="filters"><label className="search-field"><Search size={17} /><input value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Найти материал" aria-label="Найти материал в архиве" /></label></div>
    {notice && <Notice type="success">{notice}</Notice>}{error && <Notice>{error}</Notice>}
    {loading ? <Loading /> : items.length ? <div className="archive-manager-list">{items.map((item) => <article className="archive-manager-item" key={item.id}>
      <PrivateMediaPreview item={item} />
      <form className="archive-manager-fields" onSubmit={(event) => void save(event, item)}>
        <span className={`application-status status-${item.status === "approved" ? "approved" : item.status === "rejected" ? "rejected" : "pending"}`}>{item.status === "approved" ? "Опубликовано" : item.status === "rejected" ? "Отклонено" : "На проверке"}</span>
        <label>Название<input name="title" defaultValue={item.title} maxLength={200} required /></label>
        <label>Категория<select name="category" defaultValue={item.category}>{Object.entries(mediaCategoryLabel).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
        <label>Описание<textarea name="description" defaultValue={item.description} rows={3} maxLength={5000} /></label>
        <label>Заменить файл<input name="file" type="file" accept={item.kind === "video" ? "video/mp4,video/quicktime,video/webm" : "image/jpeg,image/png,image/webp"} /></label>
        <div className="application-actions"><button className="button button-red" disabled={busyId === item.id}>Сохранить</button>{item.status === "pending" && <><button type="button" className="button button-outline" disabled={busyId === item.id} onClick={() => void moderate(item, "approved")}>Опубликовать</button><button type="button" className="button button-outline" disabled={busyId === item.id} onClick={() => void moderate(item, "rejected")}>Отклонить</button></>}<button type="button" className="button button-outline" disabled={busyId === item.id} onClick={() => void remove(item)}>Удалить</button></div>
      </form>
    </article>)}</div> : <Empty>Материалов в архиве нет.</Empty>}
    <Pagination page={page} pageCount={pageCount} onPageChange={setPage} />
  </div>;
}

function CoachDashboard() {
  const { user, loading: authLoading } = useSession();
  const [applications, setApplications] = useState<RegistrationApplication[]>([]);
  const [registeredAthletes, setRegisteredAthletes] = useState<RegisteredAthlete[]>([]);
  const [athleteCount, setAthleteCount] = useState(0);
  const [athletePage, setAthletePage] = useState(1);
  const [athletePageCount, setAthletePageCount] = useState(1);
  const [summary, setSummary] = useState<RegistrationSummary>({ total: 0, pending: 0, approved: 0, rejected: 0 });
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageCount, setPageCount] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [actionId, setActionId] = useState<number | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const isCoach = isClubManager(user);

  useEffect(() => {
    if (authLoading || !isCoach) return;
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");
      const params: Record<string, string> = { page: String(page), page_size: "100" };
      if (statusFilter !== "ALL") params.status = statusFilter;
      if (search.trim()) params.search = search.trim();
      try {
        const [listResponse, summaryResponse, athleteResponse] = await Promise.all([
          api.get("/registration-applications/", { params }),
          api.get("/registration-applications/summary/"),
          api.get("/registration-applications/athletes/", { params: { page: athletePage, page_size: "20", ...(search.trim() ? { search: search.trim() } : {}) } }),
        ]);
        setApplications(listResponse.data.results ?? listResponse.data);
        setPageCount(listResponse.data.count ? Math.ceil(listResponse.data.count / 100) : 1);
        setSummary(summaryResponse.data);
        setRegisteredAthletes(athleteResponse.data.results ?? athleteResponse.data);
        setAthleteCount(athleteResponse.data.count ?? athleteResponse.data.length ?? 0);
        setAthletePageCount(athleteResponse.data.count ? Math.ceil(athleteResponse.data.count / 20) : 1);
      } catch (e) { setError(errorMessage(e)); }
      finally { setLoading(false); }
    }, search.trim() ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [authLoading, isCoach, statusFilter, search, page, athletePage, reloadKey]);

  async function review(application: RegistrationApplication, decision: "APPROVED" | "REJECTED") {
    const actionLabel = decision === "APPROVED" ? "одобрить заявку" : "отклонить заявку";
    if (!window.confirm(`Вы уверены, что хотите ${actionLabel} ${application.first_name} ${application.last_name}?`)) return;
    setActionId(application.id);
    setError("");
    setNotice("");
    try {
      await api.post(`/registration-applications/${application.id}/review/`, { status: decision });
      setNotice(decision === "APPROVED" ? "Заявка одобрена. Пользователю назначена роль спортсмена." : "Заявка отклонена.");
      setReloadKey((value) => value + 1);
    } catch (e) { setError(errorMessage(e)); }
    finally { setActionId(null); }
  }

  if (authLoading) return <div className="container page-wrap"><Loading /></div>;
  if (!isCoach) return <div className="container page-wrap"><PageTitle eyebrow="ДОСТУП ОГРАНИЧЕН" title="Панель тренера" lead="Эта страница доступна только тренеру и администратору клуба." /><Link className="button button-red" to="/login">Войти в аккаунт тренера <ArrowRight size={15} /></Link></div>;

  const filters: [string, string, number][] = [
    ["ALL", "Все", summary.total], ["PENDING", "Новые", summary.pending],
    ["APPROVED", "Одобрены", summary.approved], ["REJECTED", "Отклонены", summary.rejected],
  ];
  return <div className="container page-wrap coach-dashboard"><PageTitle eyebrow="ЗАКРЫТАЯ ПАНЕЛЬ" title="Панель тренера" lead="Управляйте заявками участников, списком спортсменов и архивом клуба." />
    <div className="application-metrics">{[["Всего", summary.total], ["Новые", summary.pending], ["Одобрены", summary.approved], ["Отклонены", summary.rejected]].map(([label, count]) => <div className="application-metric" key={label}><span>{label}</span><strong>{count}</strong></div>)}</div>
    {notice && <Notice type="success">{notice}</Notice>}{error && <Notice>{error}</Notice>}
    <div className="application-toolbar"><div className="tabs" role="tablist" aria-label="Фильтр заявок">{filters.map(([key, label, count]) => <button type="button" role="tab" aria-selected={statusFilter === key} className={statusFilter === key ? "active" : ""} key={key} onClick={() => { setStatusFilter(key); setPage(1); }}>{label} <span>{count}</span></button>)}</div><label className="search-field"><Search size={17} /><input aria-label="Поиск заявки и спортсмена" placeholder="Имя, фамилия или телефон" value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); setAthletePage(1); }} /></label></div>
    {loading ? <Loading /> : applications.length ? <><div className="application-table-wrap"><table className="application-table"><thead><tr><th>Имя</th><th>Фамилия</th><th>Телефон</th><th>Дата</th><th>Статус</th><th>Решение</th></tr></thead><tbody>{applications.map((application) => <tr key={application.id}><td>{application.first_name}</td><td>{application.last_name}</td><td>{application.phone ? <a href={`tel:${application.phone}`}>{application.phone}</a> : "—"}</td><td>{new Date(application.created_at).toLocaleString("ru-RU")}</td><td><span className={`application-status status-${application.status.toLowerCase()}`}>{application.status === "PENDING" ? "Новая" : application.status === "APPROVED" ? "Одобрена" : "Отклонена"}</span></td><td>{application.status === "PENDING" && <div className="application-actions"><button className="button button-red" disabled={actionId === application.id} onClick={() => void review(application, "APPROVED")}>Одобрить</button><button className="button button-outline" disabled={actionId === application.id} onClick={() => void review(application, "REJECTED")}>Отклонить</button></div>}<details className="application-details"><summary>Подробности</summary><p>{application.first_name} {application.last_name}</p><p>{application.phone || "Телефон не указан"}</p><small>Создана: {new Date(application.created_at).toLocaleString("ru-RU")}{application.reviewed_at ? ` · Рассмотрена: ${new Date(application.reviewed_at).toLocaleString("ru-RU")}` : ""}{application.reviewed_by_name ? ` · ${application.reviewed_by_name}` : ""}</small></details></td></tr>)}</tbody></table></div><Pagination page={page} pageCount={pageCount} onPageChange={setPage} /></> : <Empty>Заявок с такими параметрами пока нет.</Empty>}
    <section className="section-inner coach-roster"><SectionTitle label="СПОРТСМЕНЫ КЛУБА" title={`Зарегистрированные спортсмены · ${athleteCount}`} /><div className="application-table-wrap"><table className="application-table"><thead><tr><th>Имя</th><th>Фамилия</th><th>Телефон</th><th>Дата регистрации</th></tr></thead><tbody>{registeredAthletes.map((athlete) => <tr key={athlete.id}><td>{athlete.first_name || "—"}</td><td>{athlete.last_name || "—"}</td><td>{athlete.phone ? <a href={`tel:${athlete.phone}`}>{athlete.phone}</a> : "—"}</td><td>{new Date(athlete.date_joined).toLocaleDateString("ru-RU")}</td></tr>)}</tbody></table></div>{!registeredAthletes.length && !loading && <Empty>Спортсмены пока не зарегистрированы.</Empty>}<Pagination page={athletePage} pageCount={athletePageCount} onPageChange={setAthletePage} /></section>
    <section className="section-inner coach-archive-manager"><SectionTitle label="ПУБЛИКАЦИИ" title="Управление архивом" /><SubmissionForm onUploaded={() => setReloadKey((value) => value + 1)} /><ArchiveManager externalReloadKey={reloadKey} /></section>
  </div>;
}

function Dashboard() {
  const { user } = useSession();
  const location = useLocation();
  const [profile, setProfile] = useState<Athlete | null>(null);
  const [dashboard, setDashboard] = useState<Record<string, unknown> | null>(null);
  const [pendingMedia, setPendingMedia] = useState<Media[]>([]);
  const [achievementSubmissions, setAchievementSubmissions] = useState<Achievement[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [moderatingId, setModeratingId] = useState<number | null>(null);
  useEffect(() => {
    if (!user || user.role === "applicant") return;
    api.get("/dashboard/").then(({ data }) => setDashboard(data)).catch((e) => setError(errorMessage(e)));
    api.get("/media/?status=pending").then(({ data }) => setPendingMedia(data.results ?? data)).catch((e) => setError(errorMessage(e)));
    if (user?.athlete_id) api.get(`/athletes/${user.athlete_id}/`).then(({ data }) => setProfile(data)).catch(() => setProfile(null));
    if (user?.role === "athlete") api.get("/achievements/?mine=true").then(({ data }) => setAchievementSubmissions(data.results ?? data)).catch((e) => setError(errorMessage(e)));
  }, [user]);
  async function update(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!profile) return;
    const form = new FormData(event.currentTarget);
    if (!form.get("started_training")) form.delete("started_training");
    const newProfilePhoto = form.get("profile_photo");
    setBusy(true);
    setNotice("");
    try {
      const response = await api.patch(`/athletes/${profile.id}/`, form);
      setProfile(response.data);
      setNotice(newProfilePhoto instanceof File && newProfilePhoto.size > 0
        ? "Профиль обновлён. Новая фотография останется приватной до одобрения клубом."
        : "Профиль обновлён.");
    } catch (e) { setNotice(errorMessage(e)); }
    finally { setBusy(false); }
  }
  async function submitAchievement(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setNotice("");
    try {
      await api.post("/achievements/", Object.fromEntries(new FormData(form).entries()));
      const { data } = await api.get("/achievements/?mine=true");
      setAchievementSubmissions(data.results ?? data);
      setNotice("Достижение отправлено на модерацию.");
      form.reset();
    } catch (e) { setNotice(errorMessage(e)); }
    finally { setBusy(false); }
  }
  async function moderate(id: number, decision: "approved" | "rejected") {
    setModeratingId(id);
    setNotice("");
    try {
      await api.post(`/media/${id}/moderate/`, { status: decision });
      setPendingMedia((items) => items.filter((item) => item.id !== id));
      setNotice(decision === "approved" ? "Материал опубликован." : "Материал отклонён.");
    } catch (e) { setNotice(errorMessage(e)); }
    finally { setModeratingId(null); }
  }
  if (!user) return <div className="container page-wrap"><PageTitle eyebrow="ЛИЧНЫЙ КАБИНЕТ" title="Войдите в аккаунт" /><Link className="button button-red" to="/login">Войти <ArrowRight size={15} /></Link></div>;
  if (user.role === "applicant") {
    const statusLabel = user.registration_status === "APPROVED" ? "Одобрена" : user.registration_status === "REJECTED" ? "Отклонена" : "Ожидает рассмотрения";
    const statusText = user.registration_status === "APPROVED"
      ? "Ваша заявка одобрена! Обновите страницу, чтобы открыть кабинет спортсмена."
      : user.registration_status === "REJECTED"
        ? "К сожалению, ваша заявка отклонена. Свяжитесь с клубом, если считаете, что это ошибка."
        : "Ваша заявка ожидает рассмотрения тренером. Доступ к кабинету спортсмена откроется после одобрения.";
    return <div className="container page-wrap"><PageTitle eyebrow="ЛИЧНЫЙ КАБИНЕТ" title={`Здравствуйте, ${user.first_name}`} lead="Статус заявки на вступление в SPORT CLUB ALTAIR." />{location.state?.registrationSubmitted && <Notice type="success">Ваша заявка успешно отправлена! Ожидайте подтверждения тренера.</Notice>}<section className="registration-status-panel"><span className={`application-status status-${(user.registration_status || "PENDING").toLowerCase()}`}>{statusLabel}</span><p>{statusText}</p>{user.registration_status === "APPROVED" && <button className="button button-red" onClick={() => window.location.reload()}>Обновить доступ <ArrowRight size={15} /></button>}</section></div>;
  }
  const privileged = isClubManager(user);
  const canModerate = privileged;
  const roleLabel = user.is_superuser ? "SuperAdmin" : user.role === "athlete" ? "Спортсмен" : user.role === "assistant_coach" ? "Помощник тренера" : user.role === "coach" ? "Тренер" : user.role === "head_coach" ? "Главный тренер" : "Администратор";
  return <div className="container page-wrap"><PageTitle eyebrow="ЛИЧНЫЙ КАБИНЕТ" title={`Здравствуйте, ${user.first_name || user.username}`} lead="Управляйте профилем и отправляйте материалы на проверку." />{error && <Notice>{error}</Notice>}
    <div className="dashboard-grid"><div className="dashboard-card"><span className="eyebrow">ВАША РОЛЬ</span><h2>{roleLabel}</h2><p>Разрешения и публикации контролируются на сервере.</p>{privileged && <a className="text-link" href="/admin/" target="_blank" rel="noreferrer">Открыть Django Admin <ArrowRight size={15} /></a>}</div>
      <div className="dashboard-card"><span className="eyebrow">МОДЕРАЦИЯ</span><h2>{String(dashboard?.pending_media ?? 0)}</h2><p>{privileged ? `Спортсменов в базе: ${dashboard?.athletes ?? 0}` : "Ваших материалов ожидают проверки"}</p></div></div>
    {profile && <form className="profile-editor" onSubmit={update} encType="multipart/form-data"><span className="eyebrow">ПРОФИЛЬ СПОРТСМЕНА</span><h2>Разрешённые данные</h2><label>Биография<textarea name="bio" defaultValue={profile.bio} rows={4} maxLength={5000} /></label><div className="form-grid"><label>Весовая категория<input name="weight_category" defaultValue={profile.weight_category} /></label><label>Пояс<select name="belt" defaultValue={profile.belt}><option value="">Не указан</option>{Object.entries(beltLabel).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label><label>Дата начала занятий<input name="started_training" type="date" defaultValue={profile.started_training || ""} /></label><label>Фотография профиля<input name="profile_photo" type="file" accept="image/jpeg,image/png,image/webp" /></label></div><button className="button button-red" disabled={busy}>{busy ? "Сохраняем…" : "Сохранить профиль"} <Check size={15} /></button><p className="muted">Имя, возрастная категория, согласие представителя и публичность профиля изменяются только клубом.</p></form>}
    {user.role === "athlete" && !profile && <Empty>Кабинет спортсмена не настроен. Обратитесь к администратору клуба.</Empty>}
    {user.role === "athlete" && <><form className="profile-editor" onSubmit={submitAchievement}><span className="eyebrow">СПОРТИВНАЯ ИСТОРИЯ</span><h2>Предложить достижение</h2><label>Название<input name="title" required maxLength={200} /></label><label>Дата<input name="date" type="date" /></label><label>Описание<textarea name="description" rows={3} /></label><button className="button button-red" disabled={busy}>{busy ? "Отправляем…" : "Отправить на модерацию"} <ArrowRight size={15} /></button></form>{achievementSubmissions.length > 0 && <section className="section-inner"><SectionTitle label="ВАШИ МАТЕРИАЛЫ" title="Отправленные достижения" />{achievementSubmissions.map((item) => <div className="submission-status" key={item.id}><strong>{item.title}</strong><span>{item.is_published ? "Опубликовано" : "На модерации"}</span></div>)}</section>}</>}
    {notice && <Notice type={["обновлён", "отправлено", "опубликован", "отклонён"].some((word) => notice.includes(word)) ? "success" : "error"}>{notice}</Notice>}
    {pendingMedia.length > 0 && <section className="section-inner"><SectionTitle label="ОЧЕРЕДЬ ПРОВЕРКИ" title="Материалы на модерации" />{pendingMedia.map((item) => <article className="moderation-item" key={item.id}><div className="moderation-preview">{item.kind === "photo" ? <img src={mediaUrl(item.file)} alt={item.title} /> : <video controls preload="metadata" src={mediaUrl(item.file)} />}</div><div className="moderation-details"><span className="eyebrow">{item.category} · {item.author_name}</span><h3>{item.title}</h3><p>{item.description}</p>{canModerate ? <div className="moderation-actions"><button className="button button-red" disabled={moderatingId === item.id} onClick={() => moderate(item.id, "approved")}>Одобрить</button><button className="button button-outline" disabled={moderatingId === item.id} onClick={() => moderate(item.id, "rejected")}>Отклонить</button></div> : <span className="pending-label">На проверке у тренера или администратора</span>}</div></article>)}</section>}
    <div className="submit-callout"><span>ПУБЛИКАЦИИ</span><p>Новые фото и видео проходят проверку перед появлением в публичном архиве.</p><Link to="/archive" className="text-link">Перейти в архив <ArrowRight size={15} /></Link></div>
  </div>;
}

function App() {
  return <SessionProvider><PageShell><Routes>
    <Route path="/" element={<Home />} /><Route path="/about" element={<About />} />
    <Route path="/coaches" element={<Coaches />} /><Route path="/coaches/:id" element={<CoachDetail />} />
    <Route path="/athletes" element={<Athletes />} /><Route path="/athletes/:id" element={<AthleteDetail />} />
    <Route path="/competitions" element={<Competitions />} /><Route path="/achievements" element={<Achievements />} />
    <Route path="/archive" element={<MediaPage />} /><Route path="/media" element={<MediaPage />} /><Route path="/schedule" element={<Schedule />} />
    <Route path="/contacts" element={<Contacts />} /><Route path="/login" element={<AuthPage mode="login" />} />
    <Route path="/register" element={<AuthPage mode="register" />} /><Route path="/change-password" element={<ChangePasswordPage />} /><Route path="/dashboard" element={<Dashboard />} /><Route path="/coach/dashboard" element={<CoachDashboard />} />
    <Route path="*" element={<div className="container page-wrap"><PageTitle eyebrow="404" title="Страница не найдена" /><Link to="/" className="text-link">На главную <ArrowRight size={15} /></Link></div>} />
  </Routes></PageShell></SessionProvider>;
}

export default App;
