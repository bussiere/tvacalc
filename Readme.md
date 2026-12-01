Pour lancer le programme

uv run tva_app.py

sinon lancer.sh (ne pas oublier de le chmoder avec chmod +x lancer.sh)



Pour installer uv, le moyen le plus rapide et recommandé est d'utiliser le script d'installation autonome officiel qui ne nécessite pas d'avoir déjà Python sur votre machine. [1] (https://docs.astral.sh/uv/getting-started/installation/), [2] (https://www.docstring.fr/blog/quest-ce-que-uv-en-python/), [3] (https://pydevtools.com/handbook/how-to/how-to-install-uv-on-windows/)

1. Méthode recommandée (Installateur autonome)

Ouvrez votre terminal et exécutez la commande correspondant à votre système d'exploitation :
• Sur macOS et Linux (ou WSL) :bash
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```
Ne pas oublier le proxy 
Use code with caution.
• Sur Windows (via PowerShell) : [1] (https://www.linoa.com/blog/posts/2025/python-uv-introduction/), [2] (https://www.docstring.fr/blog/quest-ce-que-uv-en-python/)
powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
Use code with caution.
(Une fois l'installation terminée, redémarrez votre terminal pour que la commande soit reconnue). [1] (https://openclassrooms.com/courses/8445356-gerez-votre-environnement-python-avec-uv/8465886-installez-uv-et-lancez-votre-premier-environnement-virtuel), [2] (https://pydevtools.com/handbook/how-to/how-to-install-uv-on-windows/)

2. Alternatives via un gestionnaire de paquets

Si vous préférez passer par vos outils habituels : [1] (https://docs.astral.sh/uv/getting-started/installation/), [2] (https://pydevtools.com/handbook/how-to/how-to-install-uv-on-windows/)
• Homebrew (macOS / Linux) : brew install uv
• WinGet (Windows) : winget install --id=astral-sh.uv -e
• Scoop (Windows) : scoop install main/uv
• pipx ou pip (si Python est déjà installé) : pipx install uv ou pip install uv [1] (https://www.stephane-robert.info/docs/developper/programmation/python/uv/), [2] (https://www.linoa.com/blog/posts/2025/python-uv-introduction/), [3] (https://pydevtools.com/handbook/how-to/how-to-install-uv-on-windows/), [4] (https://docs.astral.sh/uv/getting-started/installation/)

3. Vérifier et mettre à jour

• Vérifier l'installation : Tapez uv --version pour confirmer que l'outil est bien installé.
• Mettre à jour : Si vous avez utilisé l'installateur autonome, il vous suffit de lancer uv self update. [1] (https://pypi.org/project/uv/), [2] (https://www.docstring.fr/blog/quest-ce-que-uv-en-python/), [3] (https://docs.astral.sh/uv/getting-started/installation/)
Pour plus de détails ou des configurations avancées (comme Docker ou Cargo), consultez la documentation officielle d'installation d'uv. [1] (https://docs.astral.sh/uv/getting-started/installation/)
Si vous le souhaitez, je peux vous montrer comment :
• Initialiser un nouveau projet Python avec uv
• Migrer un projet existant (depuis pip ou Poetry)
• Gérer plusieurs versions de Python sur votre machine
Dites-moi ce que vous aimeriez faire ensuite.
