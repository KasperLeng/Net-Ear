-- Reference DDL aligned with app mapRowToPost (public.comments)

create table public.comments (
  title text not null,
  url text not null,
  author text null,
  date date null,
  views numeric null,
  likes numeric null,
  comments numeric null,
  solved boolean null,
  preview text null,
  body text null,
  issues text null,
  tag text null,
  product_model text null,
  sentiment text null,
  "Category_confidence" text null,
  constraint comments_pkey primary key (title)
) tablespace pg_default;

alter table public.comments enable row level security;

create policy "Allow public read comments"
  on public.comments
  for select
  to anon, authenticated
  using (true);
