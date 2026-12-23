# Configurar a lista de presentes

Edite `presentes.json` nesta pasta. Cada objeto da lista representa um cartão:

- `id`: identificador único em letras, números ou hífens; não altere depois de divulgar o link Pix.
- `titulo`: nome do presente.
- `imagem`: caminho da imagem em `/static/` ou URL completa.
- `valor`: valor numérico em reais, usando ponto decimal, por exemplo `"250.00"`. O site formata para reais e usa esse valor no Pix.

Para adicionar outro presente, copie um objeto completo, cole dentro da lista e separe os objetos com vírgula. Os três cartões atuais são exemplos; substitua os dados e a imagem provisória.

A grade organiza três cartões por linha em telas maiores e se adapta a telas menores. Depois de salvar o JSON, atualize a página; não é necessário rodar migrações.

Depois, entre como administradora e acesse `/configurar-pix/` para salvar a chave Pix, o nome do recebedor e a cidade. Quando o presente tiver um valor válido, o botão abrirá sua página Pix com QR Code e código copia e cola.
