-- 在 Supabase SQL Editor 中执行此文件
-- https://supabase.com/dashboard/project/aweafsnwycyhgnxrfmul/sql/new

-- 1. 创建 analyses 表
CREATE TABLE IF NOT EXISTS public.analyses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticker TEXT NOT NULL,
    stock_data JSONB NOT NULL,
    analysis JSONB NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. 开启 RLS
ALTER TABLE public.analyses ENABLE ROW LEVEL SECURITY;

-- 3. 允许 anon 角色读写（开发用）
CREATE POLICY "Allow anon select" ON public.analyses
    FOR SELECT TO anon USING (true);

CREATE POLICY "Allow anon insert" ON public.analyses
    FOR INSERT TO anon WITH CHECK (true);
