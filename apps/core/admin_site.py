from unfold.sites import UnfoldAdminSite


class DokNovaAdminSite(UnfoldAdminSite):
    site_header = "DokNova — Administration"
    site_title = "DokNova"
    index_title = "Tableau de bord"


doknova_admin_site = DokNovaAdminSite(name="admin")
