-- 开发环境 RLS 策略（在 Supabase SQL Editor 或通过 MCP apply_migration 执行）

create policy "Allow anon select stock_info"
  on public.stock_info for select to anon using (true);

create policy "Allow anon insert stock_info"
  on public.stock_info for insert to anon with check (true);

create policy "Allow anon select stock_analysis"
  on public.stock_analysis for select to anon using (true);

create policy "Allow anon insert stock_analysis"
  on public.stock_analysis for insert to anon with check (true);

do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conname = 'stock_analysis_risk_level_check'
  ) then
    alter table public.stock_analysis
      add constraint stock_analysis_risk_level_check
      check (risk_level in ('Low', 'Medium', 'High'));
  end if;
end $$;
