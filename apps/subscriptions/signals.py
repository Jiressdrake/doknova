# Les vérifications de fonctionnalités d'abonnement sont effectuées directement
# dans les vues et services concernés via subscriptions.services.has_feature(),
# sans signal — évite les effets de bord lors des sauvegardes de profil.
