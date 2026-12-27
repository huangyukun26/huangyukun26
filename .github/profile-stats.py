"""Render a self-contained GitHub profile card using only aggregate data."""
from collections import Counter
from html import escape
import json
from pathlib import Path
import subprocess

query = """
query {
  user(login:"huangyukun26") {
    repositories(first:100, ownerAffiliations:OWNER, isFork:false) {
      nodes { isPrivate languages(first:30,orderBy:{field:SIZE,direction:DESC}) {
        edges { size node { name } }
      } }
    }
    contributionsCollection {
      commitContributionsByRepository(maxRepositories:100) {
        repository { isPrivate }
        contributions(first:1) { totalCount }
      }
      totalCommitContributions totalIssueContributions totalPullRequestContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""
def render(user):
    repos = user["repositories"]["nodes"]
    stats = user["contributionsCollection"]
    # Verify the two data sources independently, without logging repository names.
    private = [r for r in repos if r["isPrivate"]]
    language_sources = sum(bool(r["languages"]["edges"]) for r in private)
    private_activity = any(
        entry.get("repository") and entry["repository"]["isPrivate"]
        and entry["contributions"]["totalCount"] > 0
        for entry in stats["commitContributionsByRepository"]
    )
    print(f"Private non-forks: {len(private)}; with languages: {language_sources}; "
          f"private commit activity detected: {private_activity}")
    calendar = stats["contributionCalendar"]
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]][-30:]
    assert len(days) == 30
    langs = Counter()
    for repo in repos:
        for item in repo["languages"]["edges"]:
            langs[item["node"]["name"]] += item["size"]
    assert langs
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 432" width="960" height="432">',
           '<title>GitHub activity and accessible repository languages</title>',
           '<rect width="960" height="432" rx="16" fill="#09142e"/>',
           '<path d="M486 26V219 M32 240H928" stroke="#273d60"/>']
    def label(x, y, value, size=17, color="#a9bddb", bold=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{bold}" text-anchor="{anchor}">{escape(str(value))}</text>')
    label(34,44,"GitHub Stats",23,"#e2f1ff",700)
    label(450,44,"Past year",15,anchor="end")
    for i,(name,num) in enumerate([
        ("Contributions",calendar["totalContributions"]),
        ("Commits",stats["totalCommitContributions"]),
        ("Pull requests",stats["totalPullRequestContributions"]),
        ("Issues",stats["totalIssueContributions"])]):
        x,y=34+i%2*222,102+i//2*81
        label(x,y,f"{num:,}",31,"#8cd9ff",700)
        label(x,y+24,name)
    label(520,44,"Top Languages",23,"#e2f1ff",700)
    label(925,44,"Public + private" if language_sources else "Public only",15,anchor="end")
    rows = langs.most_common(5)
    total = sum(langs.values())
    if len(langs)>5:
        rows.append(("Other",total-sum(v for _,v in rows)))
    offset=520
    for i,(name,value) in enumerate(rows):
        color=["#81d6ff","#7389ff","#b999ff","#52d4b7","#f6cf83","#72829f"][i]
        width=405*value/total
        svg.append(f'<rect x="{offset:.2f}" y="72" width="{width:.2f}" height="12" fill="{color}"/>')
        offset+=width
        x,y=525+i%2*212,121+i//2*40
        svg.append(f'<circle cx="{x}" cy="{y-6}" r="5" fill="{color}"/>')
        label(x+13,y,name[:13],16,"#deedff")
        label(x+186,y,f"{value/total:.1%}",15,anchor="end")
    counts=[d["contributionCount"] for d in days]
    label(34,281,"Contributions",22,"#e2f1ff",700)
    label(925,280,f'{sum(counts)} total   /   {days[0]["date"]} — {days[-1]["date"]}',16,anchor="end")
    for i,n in enumerate(counts):
        h=max(3,86*n/max(1,max(counts)))
        x=34+30*i
        svg.append(f'<rect x="{x}" y="{390-h:.1f}" width="21" height="{h:.1f}" rx="3" fill="{"#83d7ff" if n else "#2c4269"}"><title>{days[i]["date"]}: {n}</title></rect>')
        if i%5==0 or i==29:
            label(x+10,416,days[i]["date"][5:],13,anchor="middle")
    return "".join(svg)+"</svg>\n"

if __name__ == "__main__":
    data=json.loads(subprocess.check_output(["gh","api","graphql","-f","query="+query], stderr=subprocess.DEVNULL))
    if data.get("errors"):
        raise RuntimeError("Could not retrieve profile statistics")
    Path("assets/profile-stats.svg").write_text(render(data["data"]["user"]),encoding="utf-8")
