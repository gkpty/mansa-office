import Office from "@/components/Office";
import { agents } from "@/lib/agents";

export default function Home() {
  return <Office agents={agents} />;
}
