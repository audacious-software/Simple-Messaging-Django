/* global moment, alert, FormData, $ */

$(document).ready(function () {
  const csrftoken = $('[name=csrfmiddlewaretoken]').val()

  function csrfSafeMethod (method) {
    return (/^(GET|HEAD|OPTIONS|TRACE)$/.test(method))
  }

  $.ajaxSetup({
    beforeSend: function (xhr, settings) {
      if (!csrfSafeMethod(settings.type) && !this.crossDomain) {
        xhr.setRequestHeader('X-CSRFToken', csrftoken)
      }
    }
  })

  const createLabel = function (label, messageId) {
    let labelHtml = '<span class="badge border border-white mb-1 d-inline-flex align-items-center ms-1">'
    labelHtml += `  <span class="">${label}</span>`
    labelHtml += `  <a class="material-icons text-decoration-none text-white align-text-top" style="font-size: 14px;" href="#" data-message-id="${messageId}" data-label="${label}">close</a>`
    labelHtml += '</span>'

    return labelHtml
  }

  const cachedMessages = {}

  const addLabelModal = new bootstrap.Modal('#add_label_modal', {}) // eslint-disable-line no-undef

  const loadMessages = function (messages, loadMore = false, since = 0) {
    const toScroll = []
    const noScroll = []

    const scrollTo = {}

    $.each(messages, function (index, message) {
      if (since !== 0 && scrollTo[message.channel] === undefined && message.timestamp > since) {
        scrollTo[message.channel] = message.timestamp
      }

      let itemHtml = ''

      const formattedTime = moment(message.timestamp * 1000).format('MMMM Do YYYY, h:mm:ss a')

      if (message.direction === 'from-user') {
        let bgClass = 'bg-secondary'
        let errorIcon = ''

        if (message.error) {
          bgClass = 'bg-danger'
          errorIcon = '(Error encountered sending message&#8230;)'
        }

        itemHtml += '<div class="row mt-3" data-timestamp="' + message.timestamp + '">'
        itemHtml += '    <div class="col-md-8">'
        itemHtml += `      <div class="card text-white ${bgClass}" style="border-radius: 16px 16px 16px 4px;">`
        itemHtml += '        <div class="card-body">'

        if (message.message !== undefined && message.message !== '') {
          itemHtml += '          <p class="card-text">' + message.message.replaceAll('\n', '<br />') + '</p>'
        }

        $.each(message.media_urls, function (index, mediaUrl) {
          if (mediaUrl[1].startsWith('image/')) {
            itemHtml += '          <p class="card-text"><img src="' + mediaUrl[0] + '" class="w-100"></p>'
          } else if (mediaUrl[1].startsWith('audio/')) {
            itemHtml += '          <p class="card-text"><audio controls class="w-100"><source src="' + mediaUrl[0] + '" type="' + mediaUrl[1] + '"></audio></p>'
          } else if (mediaUrl[1].startsWith('video/')) {
            itemHtml += '          <p class="card-text"><video controls class="w-100"><source src="' + mediaUrl[0] + '" type="' + mediaUrl[1] + '"></video></p>'
          } else {
            itemHtml += '          <p class="card-text"><a href="' + mediaUrl[0] + '">' + mediaUrl[1] + '</a></p>'
          }
        })

        let details = ''

        $.each(message.ui_details, function (index, detailObj) {
          details += `&bull; ${detailObj.label}: ${detailObj.value}`
        })

        itemHtml += '          <div class="d-flex justify-content-between align-baseline small">'

        if (details === '') {
          itemHtml += '<div>' + formattedTime + ' ' + errorIcon + '</div>'
        } else {
          itemHtml += '<div>' + formattedTime + ' ' + details + ' ' + errorIcon + '</div>'
        }

        itemHtml += '<div class="text-end" style="max-width: 33%;"><span class="message_labels">'

        for (const labelValue of message.labels) {
          itemHtml += createLabel(labelValue, 'out:' + message.message_id) + ' '
        }

        itemHtml += '</span><div class="d-inline-block ms-1 mb-1" style="height: 24px;"><a style="font-size: 14px;" class="material-icons text-decoration-none text-white tag_message" href="#" data-message-id="in:' + message.message_id + '">sell</a></div></div>'

        itemHtml += '          </div>'

        itemHtml += '        </div>'
        itemHtml += '      </div>'
        itemHtml += '    </div>'
        itemHtml += '    <div class="col-md-4">'
        itemHtml += '    </div>'
        itemHtml += '  </div>'
        itemHtml += '</div>'
      } else {
        let bgClass = 'bg-primary'
        let errorIcon = ''

        if (message.error) {
          bgClass = 'bg-danger'
          errorIcon = '(Error encountered sending message&#8230;)'
        }

        itemHtml += '<div class="row mt-3"  data-timestamp="' + message.timestamp + '">'
        itemHtml += '    <div class="col-md-4">'
        itemHtml += '    </div>'
        itemHtml += '    <div class="col-md-8">'
        itemHtml += `      <div class="card text-white ${bgClass}" style="border-radius: 16px 16px 4px 16px;">`
        itemHtml += '        <div class="card-body">'

        if (message.message !== undefined && message.message !== '') {
          itemHtml += '          <p class="card-text">' + message.message.replaceAll('\n', '<br />') + '</p>'
        }

        $.each(message.media_urls, function (index, mediaUrl) {
          if (mediaUrl[1].startsWith('image/')) {
            itemHtml += '          <p class="card-text"><img src="' + mediaUrl[0] + '" class="w-100"></p>'
          } else if (mediaUrl[1].startsWith('audio/')) {
            itemHtml += '          <p class="card-text"><audio controls class="w-100"><source src="' + mediaUrl[0] + '" type="' + mediaUrl[1] + '"></audio></p>'
          } else if (mediaUrl[1].startsWith('video/')) {
            itemHtml += '          <p class="card-text"><video controls class="w-100"><source src="' + mediaUrl[0] + '" type="' + mediaUrl[1] + '"></video></p>'
          } else {
            itemHtml += '          <p class="card-text"><a href="' + mediaUrl[0] + '">' + mediaUrl[1] + '</a></p>'
          }
        })

        let details = ''

        $.each(message.ui_details, function (index, detailObj) {
          details += `&bull; ${detailObj.label}: ${detailObj.value}`
        })

        itemHtml += '          <div class="d-flex justify-content-between align-baseline small">'

        if (details === '') {
          itemHtml += '<div>' + formattedTime + ' ' + errorIcon + '</div>'
        } else {
          itemHtml += '<div>' + formattedTime + ' ' + details + ' ' + errorIcon + '</div>'
        }

        itemHtml += '<div class="text-end" style="max-width: 33%;"><span class="message_labels">'

        for (const labelValue of message.labels) {
          itemHtml += createLabel(labelValue, 'out:' + message.message_id) + ' '
        }

        itemHtml += '</span><div class="d-inline-block ms-1 mb-1" style="height: 24px;"><a style="font-size: 14px;" class="material-icons text-decoration-none text-white tag_message" href="#" data-message-id="out:' + message.message_id + '">sell</a></div></div>'

        itemHtml += '          </div>'
        itemHtml += '        </div>'
        itemHtml += '      </div>'
        itemHtml += '    </div>'
        itemHtml += '  </div>'
        itemHtml += '</div>'
      }

      $('#message_box_' + message.channel).append(itemHtml)

      if (toScroll.includes(message.channel) === false) {
        toScroll.push(message.channel)
      }

      if ($('#outgoing_earcon')[0].paused || $('#outgoing_earcon')[0].ended) {
        $('#incoming_earcon')[0].play()
      }
    })

    for (const channel of window.simpleMessagingChannels) {
      if (toScroll.includes(channel[0]) === false) {
        noScroll.push(channel[0])
      }
    }

    toScroll.forEach(function (channel) {
      if (loadMore) {
        let itemHtml = ''

        itemHtml += '<div class="row mt-3 messages_load_more" data-timestamp="0">'
        itemHtml += '  <div class="col-md-12" style="padding-bottom: 16px;">'
        itemHtml += '    <center>'
        itemHtml += '      <button class="btn btn-dark button_load_messages" type="button">'
        itemHtml += '        <span class="spinner-grow spinner-grow-sm loading_spinner" role="status" aria-hidden="true"></span>'
        itemHtml += '        <span class="sr-only loading_message">Load older messages</span>'
        itemHtml += '      </button>'
        itemHtml += '    <center>'
        itemHtml += '  </div>'
        itemHtml += '</div>'

        $('#message_box_' + channel).append(itemHtml)
        $('.loading_spinner').hide()

        $('.button_load_messages').off('click')
        $('.button_load_messages').on('click', (event) => {
          event.preventDefault()

          $('.loading_message').html('Loading older messages&#8230;')
          $('.loading_spinner').show()

          fetchMessages(window.lastDestination, function () {
            $('.messages_load_more').hide()
          }, -1)
        })
      }

      const messageBox = $('#message_box_' + channel)

      const messageElements = messageBox.find('div[data-timestamp]')

      messageElements.sort(function (one, two) {
        return parseFloat($(one).data('timestamp')) - parseFloat($(two).data('timestamp'))
      }).each(function () {
        messageBox.append(this)
      })

      if (scrollTo[channel] !== undefined) {
        $(`[data-timestamp="${scrollTo[channel]}"]`).each((index, element) => {
          $('#message_box_' + channel).each((index, element) => {
            $(element).scrollTop($(element).position.top)
          })
        })
      } else {
        $('#message_box_' + channel).each((index, element) => {
          $(element).scrollTop($(element).scrollHeight)
        })
      }
    })

    noScroll.forEach(function (channel) {
      if ($('#message_box_' + channel).html().trim() === '') {
        let itemHtml = ''

        itemHtml += '<div class="row mt-3 messages_load_more" data-timestamp="0">'
        itemHtml += '  <div class="col-md-12" style="padding-bottom: 16px;">'
        itemHtml += '    <center>'
        itemHtml += '      <button class="btn btn-dark button_load_messages" type="button">'
        itemHtml += '        <span class="spinner-grow spinner-grow-sm loading_spinner" role="status" aria-hidden="true"></span>'
        itemHtml += '        <span class="sr-only loading_message">Load older messages</span>'
        itemHtml += '      </button>'
        itemHtml += '    <center>'
        itemHtml += '  </div>'
        itemHtml += '</div>'

        $('#message_box_' + channel).append(itemHtml)
        $('.loading_spinner').hide()

        $('.button_load_messages').off('click')
        $('.button_load_messages').on('click', (event) => {
          event.preventDefault()

          $('.loading_message').html('Loading older messages&#8230;')
          $('.loading_spinner').show()

          fetchMessages(window.lastDestination, function () {
            $('.messages_load_more').hide()
          }, -1)
        })
      }
    })

    $('.tag_message').off('click')

    $('.tag_message').click(function (eventObj) {
      eventObj.preventDefault()

      const messageId = $(eventObj.target).attr('data-message-id')

      const linkParent = $(eventObj.target).parent()

      $('#button_add_label').off('click')

      $('#button_add_label').click(function (eventObj) {
        const labelValue = $('#add_label_field').val()

        const payload = {
          message_id: messageId,
          label: labelValue
        }

        $.post('add-label.json', payload, function (data) {
          if (data.success) {
            linkParent.find('.message_labels').each(function (index) {
              if ($(this).html().length === 0) {
                $(this).append(createLabel(labelValue, messageId))
              } else {
                $(this).append(' &bull; ' + createLabel(labelValue, messageId))
              }
            })

            const newOption = `<option value="${labelValue}">`

            if ($('#label_options').html().includes(newOption) === false) {
              $('#label_options').append(newOption)
            }
          } else {
            alert(`Unable to add label to message: ${data.error}`)
          }

          addLabelModal.hide()
        })
      })

      $('#add_label_field').val('')

      addLabelModal.show()
    })
  }

  const fetchMessages = function (destination, success, since = 0) {
    const payload = {
      destination,
      since
    }

    let loadMore = false

    if (cachedMessages[destination] !== undefined) {
      const messages = cachedMessages[destination]

      if (since === 0 && messages.length > 0) {
        payload.since = messages[messages.length - 1].timestamp
      }
    } else {
      const now = Date.now() / 1000

      if (since === 0) {
        const windowStart = now - (2 * 7 * 24 * 60 * 60) // Two weeks

        payload.since = windowStart
      } else {
        payload.since = since
      }

      loadMore = true
    }

    $.post('messages.json', payload, function (data) {
      if (cachedMessages[destination] === undefined) {
        cachedMessages[destination] = []
      }

      const toLoad = []

      data.forEach(function (message) {
        const index = cachedMessages[destination].findIndex(stored => (stored.message === message.message) && (stored.timestamp === message.timestamp))

        if (index === -1) {
          cachedMessages[destination].push(message)

          toLoad.push(message)
        }
      })

      toLoad.sort(function (a, b) {
        return a.timestamp - b.timestamp
      })

      cachedMessages[destination].sort(function (a, b) {
        return a.timestamp - b.timestamp
      })

      loadMessages(toLoad, loadMore, since)

      success()
    })
  }

  const refreshIDs = []

  const refresh = function (start = 0) {
    if (window.lastDestination.length >= 0) {
      fetchMessages(window.lastDestination, function () {
        while (refreshIDs.length > 0) {
          const refreshID = refreshIDs.pop()

          window.clearTimeout(refreshID)
        }

        refreshIDs.push(window.setTimeout(refresh, 5000))
      }, start)
    }
  }

  const controlHeight = $('#control-bar').height() + 168

  $('.simple_message_ui_box').height($(window).height() - controlHeight)

  $('.simple_message_ui_box').click(function (event) {
    $('.simple_message_ui_box').addClass('bg-secondary-subtle')
    $('.simple_message_ui_box').removeClass('border-secondary')
    $('.simple_message_ui_box').removeClass('border-3')

    $(this).removeClass('bg-secondary-subtle')
    $(this).addClass('bg-white')
    $(this).addClass('border-secondary')
    $(this).addClass('border-3')

    window.selectedMessagingChannel = $(this).attr('id').replace('message_box_', '')
  })

  $('.simple_message_ui_box')[0].click()

  const toggleSend = function () {
    const destination = $('#destination').val()
    const message = $('#message').val().trim()

    const attachment = $('#attachment')[0].files[0]

    if (attachment === undefined && (message.length === 0 || destination.length === 0)) {
      $('#send_button').prop('disabled', true)
    } else {
      $('#send_button').prop('disabled', false)
    }
  }

  $('#destination').on('keyup change', function (e) {
    const destination = $('#destination').val()

    if (destination !== window.lastDestination) {
      $('#message_box').html('')
      window.lastDestination = destination

      if (cachedMessages[destination] !== undefined) {
        loadMessages(cachedMessages[destination])
      } else {
        refresh(window.startMessagesAt)
      }

      window.lastDestination = destination
    }

    toggleSend()
  })

  const updateCount = function () {
    const message = $('#message').val().trim()

    $('#character_count').html('Length: ' + message.length)

    if (message.length >= 140) {
      $('#character_count').addClass('text-danger')
    } else {
      $('#character_count').removeClass('text-danger')
    }
  }

  $('#message').on('keydown change', function (event) {
    if (event.key === 'Enter') {
      event.preventDefault()

      $('#send_button').click()
    } else {
      toggleSend()
      updateCount()
    }
  })

  $('#send_button').click(function (eventObj) {
    eventObj.preventDefault()

    const message = $('#message').val().trim()
    const destination = $('#destination').val() // .replace(/[^\d]/g, '');

    const attachment = $('#attachment')[0].files[0]

    const formData = new FormData()

    formData.append('destination', destination)
    formData.append('message', message)
    formData.append('channel', window.selectedMessagingChannel)
    formData.append('attachment', attachment)

    window.messageExtensionFunctions.forEach(function (extensionFunction) {
      extensionFunction(formData)
    })

    $.ajax({
      url: 'send.json',
      type: 'POST',
      success: function (data) {
        $('#message').val('')
        $('#attachment').val('')
        $('#upload_button').html('backup')

        updateCount()

        fetchMessages(destination, function () {})
      },
      data: formData,
      cache: false,
      processData: false,
      contentType: false,
      enctype: 'multipart/form-data'
    })
  })

  if (window.lastDestination !== '') {
    $('#destination').val(window.lastDestination)

    window.lastDestination = ''

    $('#destination').change()
  }

  $('.precomposed-message').click(function (eventObj) {
    eventObj.preventDefault()

    $('#message').val($(this).attr('data-message'))

    toggleSend()
  })

  $('#upload_button').click(function (eventObj) {
    $('#attachment').click()
  })

  $('#attachment').on('change', function (e) {
    if (this.files[0].size > 5 * 1024 * 1024) {
      alert('Cannot send a file larger than 5 MB. Please select another.')
      $(this).val('')
    } else {
      $('#upload_button').html('cloud_done')

      toggleSend()
    }
  })

  updateCount()
})
