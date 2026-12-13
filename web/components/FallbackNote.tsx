/** 대체 목록 안내: SPiKE 추천 서버에 닿지 않아 사이트가 많이 찾는 상품과 규칙으로 고른 목록일 때 (source "fallback") */
export default function FallbackNote({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <p className="text-[13px] text-muted">
      대체 목록이에요. 지금은 추천 서버에 닿지 않아, 많이 찾는 상품 중에서 드시는 영양제와 겹치지 않게 골랐어요.
    </p>
  );
}
